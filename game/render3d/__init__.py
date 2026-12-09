"""Software 3D rendering: meshes, model registry, camera and world renderer."""

from game.render3d.camera import Camera3D
from game.render3d.geometry import Mesh
from game.render3d.models import build_model
from game.render3d.renderer3d import Renderer3D

__all__ = ["Camera3D", "Mesh", "Renderer3D", "build_model"]
