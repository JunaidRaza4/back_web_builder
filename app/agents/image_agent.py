"""Image Service / Agent: provider-agnostic media search & generation."""

from app.core.config import Settings
from app.core.exceptions import IntegrationNotConfiguredError
from app.integrations.nexora.media import NexoraMediaAdapter
from app.schemas.media import MediaAsset


class ImageAgent:
    """Integrates with configured image provider and Nexora Media API."""

    def __init__(self, settings: Settings, media_adapter: NexoraMediaAdapter) -> None:
        self.settings = settings
        self.media_adapter = media_adapter

    async def handle_request(
        self,
        *,
        site_id: str,
        action: str,
        prompt: str,
        aspect_ratio: str,
        user_token: str,
        correlation_id: str | None = None,
    ) -> list[MediaAsset]:
        if not self.settings.image_provider or not self.settings.image_api_key:
            raise IntegrationNotConfiguredError("IMAGE_PROVIDER / IMAGE_API_KEY")

        # Real provider integration would invoke the configured provider here
        # and hand off to self.media_adapter.import_media(...)
        raise IntegrationNotConfiguredError(
            f"Image provider '{self.settings.image_provider}' adapter not yet wired."
        )
