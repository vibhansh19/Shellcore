"""
ShellCore Web API Routes
RESTful API for agent management and monitoring.
"""

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from core.config import get_settings, Settings
from core.hardware_detector import HardwareDetector


router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "ShellCore",
        "version": "0.2.0",
    }


@router.get("/status")
async def system_status(settings: Settings = Depends(get_settings)):
    """Get system status."""
    import psutil
    
    process = psutil.Process()
    mem = psutil.virtual_memory()
    
    return {
        "profile": settings.profile.value,
        "memory": {
            "used_mb": process.memory_info().rss / 1024 / 1024,
            "available_mb": mem.available / 1024 / 1024,
            "total_mb": mem.total / 1024 / 1024,
            "percent": mem.percent,
        },
        "cpu": {
            "percent": process.cpu_percent(),
            "cores": psutil.cpu_count(),
        },
        "channels": {
            "telegram": settings.channels.telegram.enabled,
            "discord": settings.channels.discord.enabled,
            "whatsapp": settings.channels.whatsapp.enabled and settings.is_feature_available("whatsapp"),
            "webchat": settings.channels.webchat.enabled,
        },
        "features": {
            "redis": settings.is_feature_available("redis"),
            "vector_memory": settings.is_feature_available("sqlite-vss") or settings.is_feature_available("chroma"),
            "prometheus": settings.is_feature_available("prometheus"),
        },
    }


@router.get("/hardware")
async def hardware_info():
    """Get hardware detection info."""
    detector = HardwareDetector()
    return detector.get_profile_recommendation()


@router.get("/profile")
async def get_profile(settings: Settings = Depends(get_settings)):
    """Get current profile information."""
    return {
        "current": settings.profile.value,
        "available": ["nano", "lite", "full", "auto"],
        "features": {
            "nano": [
                "Core agent with asyncio queue",
                "SQLite keyword memory",
                "Telegram + Discord channels",
                "Static HTML Web UI",
                "File-based plugin sandbox",
            ],
            "lite": [
                "Everything in NANO",
                "Redis event bus",
                "sqlite-vss semantic memory",
                "WhatsApp support",
                "React Web UI",
                "Docker plugin sandbox",
            ],
            "full": [
                "Everything in LITE",
                "Chroma/pgvector vector memory",
                "Prometheus + Grafana",
                "Docker-in-Docker sandbox",
                "PostgreSQL support",
                "Signal + Matrix channels",
            ],
        },
    }


@router.post("/profile/{profile}")
async def set_profile(profile: str, settings: Settings = Depends(get_settings)):
    """Set profile (requires restart to take effect)."""
    from core.config import Profile
    
    try:
        new_profile = Profile(profile.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid profile: {profile}")
    
    # Validate compatibility
    detector = HardwareDetector()
    is_compatible, message = detector.validate_profile_compatibility(new_profile)
    
    if not is_compatible:
        raise HTTPException(status_code=400, detail=message)
    
    return {
        "message": f"Profile set to {profile}. Restart ShellCore to apply changes.",
        "current": settings.profile.value,
        "new": profile,
        "compatible": True,
    }


@router.get("/channels")
async def list_channels(settings: Settings = Depends(get_settings)):
    """List configured channels."""
    channels = []
    
    if settings.channels.telegram.enabled:
        channels.append({
            "type": "telegram",
            "enabled": True,
            "configured": bool(settings.channels.telegram.bot_token),
        })
    
    if settings.channels.discord.enabled:
        channels.append({
            "type": "discord",
            "enabled": True,
            "configured": bool(settings.channels.discord.bot_token),
        })
    
    if settings.channels.whatsapp.enabled:
        whatsapp_available = settings.is_feature_available("whatsapp")
        channels.append({
            "type": "whatsapp",
            "enabled": settings.channels.whatsapp.enabled,
            "available": whatsapp_available,
            "configured": bool(settings.channels.whatsapp.session_path),
            "note": None if whatsapp_available else "Not available in NANO profile",
        })
    
    if settings.channels.webchat.enabled:
        channels.append({
            "type": "webchat",
            "enabled": True,
            "port": settings.channels.webchat.port,
        })
    
    return {"channels": channels}


@router.get("/memory/stats")
async def memory_stats(settings: Settings = Depends(get_settings)):
    """Get memory statistics."""
    # This would need access to the agent's memory backend
    # For now, return configuration info
    return {
        "backend": settings.memory.backend,
        "sqlite_path": settings.memory.sqlite_path,
        "vector_dimensions": settings.memory.vector_dimensions,
        "similarity_threshold": settings.memory.similarity_threshold,
    }


@router.get("/audit/stats")
async def audit_stats(settings: Settings = Depends(get_settings)):
    """Get audit log statistics."""
    if not settings.security.audit_enabled:
        return {"enabled": False}
    
    return {
        "enabled": True,
        "retention_days": settings.security.audit_retention_days,
        "path": settings.security.audit_path,
    }


@router.get("/vault/status")
async def vault_status(settings: Settings = Depends(get_settings)):
    """Get vault status."""
    if not settings.security.vault_enabled:
        return {"enabled": False}
    
    return {
        "enabled": True,
        "encryption": settings.security.encryption,
        "key_path": settings.security.key_path,
    }


# WebSocket endpoint for real-time updates
@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates."""
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_text()
            # Echo back for now - can be extended for real-time features
            await websocket.send_json({
                "type": "echo",
                "data": data,
            })
    except WebSocketDisconnect:
        pass


# Metrics endpoint (lightweight alternative to Prometheus in NANO/LITE)
@router.get("/metrics")
async def metrics(settings: Settings = Depends(get_settings)):
    """Get metrics in JSON format (lightweight Prometheus alternative)."""
    import psutil
    import time
    
    process = psutil.Process()
    mem = psutil.virtual_memory()
    
    return {
        "timestamp": time.time(),
        "memory": {
            "process_rss_bytes": process.memory_info().rss,
            "process_vms_bytes": process.memory_info().vms,
            "system_available_bytes": mem.available,
            "system_total_bytes": mem.total,
            "system_percent": mem.percent,
        },
        "cpu": {
            "process_percent": process.cpu_percent(),
            "system_percent": psutil.cpu_percent(),
            "cores": psutil.cpu_count(),
        },
        "disk": {
            "io_read_bytes": process.io_counters().read_bytes if hasattr(process, "io_counters") else 0,
            "io_write_bytes": process.io_counters().write_bytes if hasattr(process, "io_counters") else 0,
        },
    }
