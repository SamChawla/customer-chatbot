import streamlit as st
from typing import Optional
import os

# Try to use OpenAI SDK (xAI is compatible with OpenAI SDK)
try:
    from openai import OpenAI
    HAS_OPENAI_SDK = True
except ImportError:
    HAS_OPENAI_SDK = False
    import requests

class GrokClient:
    """Client for interacting with xAI Grok API using SDK"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.x.ai/v1"
        # Use grok-3 (grok-2-1212 was deprecated on 2025-09-15)
        self.model = "grok-3"
        
        # Initialize SDK client if available
        if HAS_OPENAI_SDK:
            self.client = OpenAI(
                api_key=api_key,
                base_url=self.base_url
            )
        else:
            self.client = None
    
    def chat(self, system_prompt: str, user_message: str) -> str:
        """
        Send a chat message to Grok API using SDK for better performance
        
        Args:
            system_prompt: System prompt/instructions
            user_message: User's message
            
        Returns:
            Response from Grok API
        """
        if not self.api_key or self.api_key == "your-grok-api-key-here":
            return self._fallback_response(user_message, "API key not configured")
        
        # Use SDK if available (faster and more reliable)
        if self.client:
            return self._chat_with_sdk(system_prompt, user_message)
        else:
            # Fallback to HTTP requests if SDK not available
            return self._chat_with_requests(system_prompt, user_message)
    
    def _chat_with_sdk(self, system_prompt: str, user_message: str) -> str:
        """Use OpenAI SDK (compatible with xAI) for faster responses"""
        try:
            # Try primary model first (fastest path)
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message}
                    ],
                    temperature=0.7,
                    max_tokens=1000,
                    timeout=10.0  # Reduced timeout for faster failure
                )
                
                if response.choices and len(response.choices) > 0:
                    return response.choices[0].message.content
            except Exception as e:
                error_str = str(e)
                # If it's a model not found error, try alternatives quickly
                if "model" in error_str.lower() or "404" in error_str or "not found" in error_str.lower() or "deprecated" in error_str.lower():
                    # Try alternative models quickly
                    alternative_models = ["grok-beta", "grok-2"]
                    for alt_model in alternative_models:
                        try:
                            response = self.client.chat.completions.create(
                                model=alt_model,
                                messages=[
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": user_message}
                                ],
                                temperature=0.7,
                                max_tokens=1000,
                                timeout=10.0
                            )
                            if response.choices and len(response.choices) > 0:
                                return response.choices[0].message.content
                        except:
                            continue
                
                # If it's a timeout or connection error, try HTTP fallback immediately
                if "timeout" in error_str.lower() or "connection" in error_str.lower():
                    return self._chat_with_requests(system_prompt, user_message)
                
                # If it's an authentication error, don't try other methods
                if "401" in error_str or "unauthorized" in error_str.lower() or "api key" in error_str.lower():
                    st.error(f"❌ Authentication error: {error_str}")
                    return self._fallback_response(user_message, f"Authentication error: {error_str}")
            
            # If primary model failed, try HTTP fallback
            return self._chat_with_requests(system_prompt, user_message)
            
        except Exception as e:
            error_msg = f"SDK error: {str(e)}"
            return self._chat_with_requests(system_prompt, user_message)
    
    def _chat_with_requests(self, system_prompt: str, user_message: str) -> str:
        """Fallback to HTTP requests if SDK not available"""
        import requests
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                "model": self.model,
                "temperature": 0.7,
                "max_tokens": 1000
            }
            
            # Reduced timeout for faster failure
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
                timeout=10  # Reduced from 20 to 10 seconds
            )
            
            if response.status_code == 200:
                data = response.json()
                if "choices" in data and len(data["choices"]) > 0:
                    return data["choices"][0]["message"]["content"]
                else:
                    error_msg = f"Unexpected response format: {data}"
                    return self._fallback_response(user_message, error_msg)
            else:
                error_msg = f"HTTP error: {response.status_code} - {response.text}"
                st.error(error_msg)
                return self._fallback_response(user_message, error_msg)
                
        except Exception as e:
            error_msg = f"Request error: {str(e)}"
            st.error(error_msg)
            return self._fallback_response(user_message, error_msg)
    
    
    def _fallback_response(self, user_message: str, error_detail: str = "") -> str:
        """Fallback response if Grok API is unavailable"""
        base_response = f"""I understand you're asking about: {user_message}

I'm currently having trouble connecting to my AI service. However, I can help you with:
- Product information about monitors, printers, and computer accessories
- Technical support questions
- Order inquiries

Please try again in a moment, or contact our support team directly for immediate assistance."""
        
        if error_detail:
            base_response += f"\n\n(Error details: {error_detail})"
        
        return base_response

