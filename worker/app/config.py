from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    app_env:str="development"
    log_level:str="INFO"
    allowed_origins:str="http://localhost:5173"
    request_timeout_seconds:float=90
    max_provider_retries:int=2
    supabase_url:str=""
    supabase_anon_key:str=""
    supabase_service_role_key:str=""
    minimax_api_key:str=""
    minimax_base_url:str="https://api.minimax.io/v1"
    minimax_model:str="MiniMax-M3.1-Flash"
    glm_api_key:str=""
    glm_base_url:str="https://open.bigmodel.cn/api/paas/v4"
    glm_model:str="glm-5.3-flash"
    nvidia_gliner2_pii_api_key:str=""
    nvidia_gliner2_pii_base_url:str="https://integrate.api.nvidia.com/v1/chat/completions"
    nvidia_nemotron_parse_api_key:str=""
    nvidia_nemotron_parse_base_url:str="https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-parse/parse"
    model_api_base_url:str=""
    model_api_key:str=""
    model_id:str=""
    model_config=SettingsConfigDict(env_file=".env",extra="ignore",case_sensitive=False)
settings=Settings()
