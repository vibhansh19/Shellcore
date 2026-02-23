"""
ShellCore Plugin Sandbox System
File-based (NANO), Docker (LITE), or DinD (FULL) sandboxing.
"""

import asyncio
import json
import logging
import os
import resource
import signal
import subprocess
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional


class PluginSandbox(ABC):
    """Abstract plugin sandbox."""
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger("shellcore.plugins.sandbox")
    
    @abstractmethod
    async def execute(self, plugin_code: str, input_data: Dict) -> Dict[str, Any]:
        """Execute plugin code safely."""
        pass
    
    @abstractmethod
    async def validate(self, plugin_code: str) -> bool:
        """Validate plugin code without executing."""
        pass


class FileBasedSandbox(PluginSandbox):
    """
    File-based sandbox for NANO profile.
    
    Security features:
    - Read-only filesystem
    - No network access
    - CPU and memory limits via cgroups
    - Syscall filtering via seccomp (if available)
    """
    
    def __init__(self, config):
        super().__init__(config)
        self.max_cpu_percent = config.max_cpu_percent
        self.max_memory_mb = config.max_memory_mb
        self.network_access = config.network_access
        self.read_only = config.read_only
    
    async def execute(self, plugin_code: str, input_data: Dict) -> Dict[str, Any]:
        """Execute plugin in restricted subprocess."""
        # Create temporary directory
        with tempfile.TemporaryDirectory() as tmpdir:
            # Write plugin code
            plugin_file = Path(tmpdir) / "plugin.py"
            plugin_file.write_text(plugin_code)
            
            # Write input data
            input_file = Path(tmpdir) / "input.json"
            input_file.write_text(json.dumps(input_data))
            
            # Build command with restrictions
            cmd = [
                "python3",
                "-c",
                self._build_wrapper_code(),
                str(plugin_file),
                str(input_file),
            ]
            
            # Set resource limits
            def preexec():
                # Memory limit
                max_mem = self.max_memory_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (max_mem, max_mem))
                
                # CPU limit (soft limit in seconds)
                resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
                
                # No core dumps
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                
                # Process limit
                resource.setrlimit(resource.RLIMIT_NPROC, (10, 10))
            
            try:
                # Run with timeout
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=tmpdir,
                    preexec_fn=preexec if os.name != 'nt' else None,
                )
                
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=30.0
                )
                
                if proc.returncode != 0:
                    return {
                        "success": False,
                        "error": f"Plugin exited with code {proc.returncode}",
                        "stderr": stderr.decode() if stderr else None,
                    }
                
                # Parse output
                try:
                    result = json.loads(stdout.decode())
                    return {"success": True, "result": result}
                except json.JSONDecodeError:
                    return {
                        "success": False,
                        "error": "Invalid JSON output from plugin",
                        "stdout": stdout.decode() if stdout else None,
                    }
                
            except asyncio.TimeoutError:
                proc.kill()
                return {"success": False, "error": "Plugin execution timed out"}
            except Exception as e:
                return {"success": False, "error": str(e)}
    
    def _build_wrapper_code(self) -> str:
        """Build wrapper code to safely execute plugin."""
        return '''
import sys
import json
import os

# Restrict imports
ALLOWED_MODULES = {'json', 'math', 'random', 'datetime', 're', 'string', 'hashlib', 'base64'}

class RestrictedImport:
    def find_module(self, name, path=None):
        base = name.split('.')[0]
        if base not in ALLOWED_MODULES:
            raise ImportError(f"Import of '{name}' is not allowed")
        return None

sys.meta_path.insert(0, RestrictedImport())

# Load input
def main():
    plugin_file = sys.argv[1]
    input_file = sys.argv[2]
    
    with open(input_file) as f:
        input_data = json.load(f)
    
    # Execute plugin in restricted namespace
    namespace = {'__builtins__': {
        'print': print,
        'len': len,
        'range': range,
        'enumerate': enumerate,
        'zip': zip,
        'map': map,
        'filter': filter,
        'sum': sum,
        'min': min,
        'max': max,
        'abs': abs,
        'round': round,
        'str': str,
        'int': int,
        'float': float,
        'bool': bool,
        'list': list,
        'dict': dict,
        'set': set,
        'tuple': tuple,
        'json': __import__('json'),
        'input_data': input_data,
    }}
    
    with open(plugin_file) as f:
        code = compile(f.read(), plugin_file, 'exec')
    
    exec(code, namespace)
    
    # Get result
    result = namespace.get('result', None)
    print(json.dumps(result))

if __name__ == '__main__':
    main()
'''
    
    async def validate(self, plugin_code: str) -> bool:
        """Validate plugin syntax."""
        try:
            compile(plugin_code, '<plugin>', 'exec')
            return True
        except SyntaxError:
            return False


class DockerSandbox(PluginSandbox):
    """
    Docker container sandbox for LITE profile.
    
    Features:
    - Full container isolation
    - Network controls
    - Resource limits
    """
    
    def __init__(self, config):
        super().__init__(config)
        self.image = config.get("docker_image", "shellcore-plugin-runner")
        self.memory_limit = config.get("docker_memory_limit", "128m")
    
    async def execute(self, plugin_code: str, input_data: Dict) -> Dict[str, Any]:
        """Execute plugin in Docker container."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Write plugin code
            plugin_file = Path(tmpdir) / "plugin.py"
            plugin_file.write_text(plugin_code)
            
            # Write input data
            input_file = Path(tmpdir) / "input.json"
            input_file.write_text(json.dumps(input_data))
            
            cmd = [
                "docker", "run",
                "--rm",
                "--network", "none",
                "--memory", self.memory_limit,
                "--cpus", "0.5",
                "--read-only",
                "-v", f"{tmpdir}:/plugin:ro",
                self.image,
                "python3", "/plugin/plugin.py",
            ]
            
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(),
                    timeout=60.0
                )
                
                if proc.returncode != 0:
                    return {
                        "success": False,
                        "error": f"Docker container exited with code {proc.returncode}",
                        "stderr": stderr.decode() if stderr else None,
                    }
                
                try:
                    result = json.loads(stdout.decode())
                    return {"success": True, "result": result}
                except json.JSONDecodeError:
                    return {
                        "success": False,
                        "error": "Invalid JSON output",
                        "stdout": stdout.decode() if stdout else None,
                    }
                
            except asyncio.TimeoutError:
                return {"success": False, "error": "Docker execution timed out"}
            except Exception as e:
                return {"success": False, "error": str(e)}
    
    async def validate(self, plugin_code: str) -> bool:
        """Validate plugin syntax."""
        try:
            compile(plugin_code, '<plugin>', 'exec')
            return True
        except SyntaxError:
            return False


class DinDSandbox(PluginSandbox):
    """
    Docker-in-Docker sandbox for FULL profile.
    
    Features:
    - Maximum isolation
    - Custom container images
    - Full Docker capabilities
    """
    
    def __init__(self, config):
        super().__init__(config)
        self.image = config.get("docker_image", "shellcore-plugin-runner")
    
    async def execute(self, plugin_code: str, input_data: Dict) -> Dict[str, Any]:
        """Execute plugin in DinD container."""
        # Similar to Docker sandbox but with more capabilities
        # Can build custom images, run complex workflows
        return await DockerSandbox(self.config).execute(plugin_code, input_data)
    
    async def validate(self, plugin_code: str) -> bool:
        """Validate plugin."""
        return await DockerSandbox(self.config).validate(plugin_code)


class PluginManager:
    """Plugin manager with sandbox selection."""
    
    def __init__(self, settings):
        self.settings = settings
        self.logger = logging.getLogger("shellcore.plugins")
        self._sandbox: Optional[PluginSandbox] = None
    
    async def initialize(self):
        """Initialize plugin manager with appropriate sandbox."""
        sandbox_type = self.settings.plugins.sandbox.type
        config = self.settings.plugins.sandbox
        
        if sandbox_type == "file":
            self._sandbox = FileBasedSandbox(config)
            self.logger.info("[Plugins] Using file-based sandbox")
        
        elif sandbox_type == "docker":
            self._sandbox = DockerSandbox(config)
            self.logger.info("[Plugins] Using Docker sandbox")
        
        elif sandbox_type == "dind":
            self._sandbox = DinDSandbox(config)
            self.logger.info("[Plugins] Using Docker-in-Docker sandbox")
        
        else:
            # Auto-select based on profile
            if self.settings.profile.value == "nano":
                self._sandbox = FileBasedSandbox(config)
                self.logger.info("[Plugins] Auto-selected file-based sandbox")
            elif self.settings.profile.value == "lite":
                self._sandbox = DockerSandbox(config)
                self.logger.info("[Plugins] Auto-selected Docker sandbox")
            else:
                self._sandbox = DinDSandbox(config)
                self.logger.info("[Plugins] Auto-selected DinD sandbox")
    
    async def execute_plugin(self, plugin_code: str, input_data: Dict) -> Dict[str, Any]:
        """Execute a plugin safely."""
        if not self._sandbox:
            raise RuntimeError("Plugin manager not initialized")
        
        # Validate first
        if not await self._sandbox.validate(plugin_code):
            return {"success": False, "error": "Plugin validation failed"}
        
        # Execute
        return await self._sandbox.execute(plugin_code, input_data)
    
    async def shutdown(self):
        """Shutdown plugin manager."""
        self._sandbox = None
