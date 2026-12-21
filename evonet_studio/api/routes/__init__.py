"""Modular domain APIRouters for the EvoNet-Studio FastAPI application."""

from evonet_studio.api.routes._shared import StudioRouteContext
from evonet_studio.api.routes.account import build_account_router
from evonet_studio.api.routes.chat import build_chat_router
from evonet_studio.api.routes.deploy import build_deploy_router
from evonet_studio.api.routes.rag import build_rag_router
from evonet_studio.api.routes.system import build_system_router
from evonet_studio.api.routes.training import build_training_router
from evonet_studio.api.routes.vision import build_vision_router

__all__ = [
    "StudioRouteContext",
    "build_account_router",
    "build_chat_router",
    "build_deploy_router",
    "build_rag_router",
    "build_system_router",
    "build_training_router",
    "build_vision_router",
]
