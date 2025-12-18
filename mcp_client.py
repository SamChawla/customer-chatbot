import requests
import json
import re
from typing import Optional, Dict, Any, List, Tuple

class MCPClient:
    """Client for interacting with MCP server via Streamable HTTP"""
    
    def __init__(self, server_url: str):
        self.server_url = server_url.rstrip('/')
        self.base_url = f"{self.server_url}/mcp"
        self._tools_cache = None
    
    def list_tools(self) -> List[Dict]:
        """
        List all available MCP tools
        
        Returns:
            List of tool definitions
        """
        if self._tools_cache:
            return self._tools_cache
        
        try:
            # Try MCP standard endpoints
            endpoints = [
                f"{self.base_url}/tools/list",
                f"{self.base_url}/tools",
                f"{self.server_url}/tools/list",
                f"{self.server_url}/tools"
            ]
            
            for endpoint in endpoints:
                try:
                    response = requests.get(endpoint, timeout=10)
                    if response.status_code == 200:
                        data = response.json()
                        # Handle different response formats
                        if isinstance(data, dict):
                            if "tools" in data:
                                tools = data["tools"]
                            elif "result" in data and isinstance(data["result"], list):
                                tools = data["result"]
                            else:
                                tools = [data]
                        elif isinstance(data, list):
                            tools = data
                        else:
                            continue
                        
                        self._tools_cache = tools
                        return tools
                except:
                    continue
        except Exception as e:
            print(f"Error listing tools: {str(e)}")
        
        return []
    
    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Optional[str]:
        """
        Call a specific MCP tool with arguments
        
        Args:
            tool_name: Name of the tool to call
            arguments: Dictionary of tool arguments
            
        Returns:
            Tool response as string, or None if error
        """
        try:
            endpoints = [
                f"{self.base_url}/tools/call",
                f"{self.base_url}/call",
                f"{self.server_url}/tools/call",
                f"{self.server_url}/call"
            ]
            
            payload = {
                "name": tool_name,
                "arguments": arguments
            }
            
            for endpoint in endpoints:
                try:
                    response = requests.post(
                        endpoint,
                        json=payload,
                        headers={"Content-Type": "application/json"},
                        timeout=10
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        return self._format_tool_response(data)
                except:
                    continue
        except Exception as e:
            print(f"Error calling tool {tool_name}: {str(e)}")
        
        return None
    
    def query(self, query: str) -> Optional[str]:
        """
        Query the MCP server with a user question
        
        Args:
            query: User's question or query
            
        Returns:
            Response from MCP server as string, or None if error
        """
        # First, try to extract customer credentials from query
        email, pin = self._extract_credentials(query)
        if email and pin:
            # Try customer lookup tools (with shorter timeout)
            try:
                customer_info = self._lookup_customer(email, pin)
                if customer_info:
                    return customer_info
            except Exception as e:
                # If customer lookup fails, continue with regular query
                pass
        
        try:
            # Try different MCP endpoints with shorter timeout
            endpoints = [
                f"{self.base_url}/query",
                f"{self.base_url}/chat",
                f"{self.base_url}/tools/list",
                self.base_url
            ]
            
            for endpoint in endpoints:
                try:
                    # Try POST request with query (very short timeout for speed)
                    response = requests.post(
                        endpoint,
                        json={"query": query, "message": query},
                        headers={"Content-Type": "application/json"},
                        timeout=2  # Very short timeout - 2 seconds max
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        return self._format_response(data)
                    
                    # Try GET request
                    response = requests.get(
                        endpoint,
                        params={"query": query},
                        timeout=2  # Very short timeout - 2 seconds max
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        return self._format_response(data)
                        
                except requests.exceptions.Timeout:
                    # Skip this endpoint if it times out
                    continue
                except requests.exceptions.RequestException:
                    continue
            
            # If all endpoints fail, try to list available tools (but don't wait long)
            try:
                tools_info = self._list_tools()
                if tools_info:
                    return tools_info
            except:
                pass
            
        except Exception as e:
            # Silently fail - we'll continue without MCP data
            pass
        
        return None
    
    def _extract_credentials(self, query: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Extract email and PIN from user query
        
        Returns:
            Tuple of (email, pin) or (None, None) if not found
        """
        # Try to find email pattern
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        email_match = re.search(email_pattern, query)
        email = email_match.group(0) if email_match else None
        
        # Try to find PIN (4-digit number)
        pin_pattern = r'\b\d{4}\b'
        pin_matches = re.findall(pin_pattern, query)
        pin = pin_matches[0] if pin_matches else None
        
        return email, pin
    
    def _lookup_customer(self, email: str, pin: str) -> Optional[str]:
        """
        Look up customer information using email and PIN
        
        Args:
            email: Customer email
            pin: Customer PIN
            
        Returns:
            Customer information as string, or None if not found
        """
        # Try different tool names for customer lookup
        tool_names = [
            "lookup_customer",
            "get_customer",
            "customer_lookup",
            "authenticate_customer",
            "get_customer_info"
        ]
        
        for tool_name in tool_names:
            result = self.call_tool(tool_name, {"email": email, "pin": pin})
            if result:
                return result
        
        # Also try with different argument names
        for tool_name in tool_names:
            result = self.call_tool(tool_name, {
                "email": email,
                "pin": pin,
                "customer_email": email,
                "customer_pin": pin
            })
            if result:
                return result
        
        return None
    
    def _format_response(self, data: Dict[Any, Any]) -> str:
        """Format MCP server response into readable string"""
        if isinstance(data, str):
            return data
        
        if isinstance(data, dict):
            # Try common response formats
            if "content" in data:
                return str(data["content"])
            if "response" in data:
                return str(data["response"])
            if "result" in data:
                return str(data["result"])
            if "data" in data:
                return str(data["data"])
            if "tools" in data:
                return self._format_tools(data["tools"])
            # Return formatted JSON if nothing else works
            return json.dumps(data, indent=2)
        
        return str(data)
    
    def _format_tools(self, tools: list) -> str:
        """Format list of tools into readable string"""
        if not tools:
            return "No tools available"
        
        formatted = "Available features:\n"
        for tool in tools:
            if isinstance(tool, dict):
                name = tool.get("name", "Unknown")
                description = tool.get("description", "No description")
                formatted += f"- {name}: {description}\n"
            else:
                formatted += f"- {tool}\n"
        
        return formatted
    
    def _list_tools(self) -> Optional[str]:
        """Try to list available tools from MCP server"""
        tools = self.list_tools()
        if tools:
            return self._format_tools(tools)
        return None
    
    def _format_tool_response(self, data: Dict[Any, Any]) -> str:
        """Format tool response into readable string"""
        if isinstance(data, str):
            return data
        
        if isinstance(data, dict):
            # Try common response formats
            if "content" in data:
                content = data["content"]
                if isinstance(content, list) and len(content) > 0:
                    # Handle MCP content array format
                    text_content = ""
                    for item in content:
                        if isinstance(item, dict) and "text" in item:
                            text_content += item["text"] + "\n"
                        else:
                            text_content += str(item) + "\n"
                    return text_content.strip()
                return str(content)
            if "text" in data:
                return str(data["text"])
            if "result" in data:
                return str(data["result"])
            if "response" in data:
                return str(data["response"])
            if "data" in data:
                return str(data["data"])
            # Return formatted JSON if nothing else works
            return json.dumps(data, indent=2)
        
        return str(data)

