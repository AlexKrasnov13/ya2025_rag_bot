from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b-instruct"

    embedding_model: str = "intfloat/multilingual-e5-base"

    top_k: int = 4
    chunk_size: int = 800
    chunk_overlap: int = 100

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    guards_enabled: bool = True

    project_root: Path = Path(__file__).resolve().parent.parent

    @property
    def index_dir(self) -> Path:
        return self.project_root / "app" / "index"

    @property
    def knowledge_base_dir(self) -> Path:
        return self.project_root / "knowledge_base"


settings = Settings()
