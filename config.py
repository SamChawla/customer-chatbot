import os
from typing import Optional

def load_env():
    """Load environment variables from .env file"""
    try:
        from dotenv import load_dotenv
        # Force reload by overriding existing env vars
        load_dotenv(override=True)
    except ImportError:
        pass  # dotenv is optional

# Load .env on module import
load_env()

class Config:
    """Configuration management for the application"""
    
    def __init__(self, reload_env: bool = False):
        if reload_env:
            load_env()
        
        # MCP Server URL
        self.mcp_server_url = os.getenv(
            "MCP_SERVER_URL",
            "https://vipfapwm3x.us-east-1.awsapprunner.com"
        )
        
        # Grok API Key
        self.grok_api_key = os.getenv("GROK_API_KEY", "")
        
        if not self.grok_api_key or self.grok_api_key == "your-grok-api-key-here":
            raise ValueError(
                "GROK_API_KEY environment variable is required. "
                "Please set it in your environment or .env file."
            )
    
    @property
    def is_configured(self) -> bool:
        """Check if all required configuration is present"""
        return bool(self.grok_api_key and self.mcp_server_url)

