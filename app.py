import streamlit as st
import os
import uuid
from grok_client import GrokClient
from mcp_client import MCPClient
from config import Config
from chat_history import ChatHistory

# Page configuration
st.set_page_config(
    page_title="Customer Support Chatbot",
    page_icon="💬",
    layout="wide"
)

# Initialize clients
@st.cache_resource
def get_clients(reload_config=False):
    config = Config(reload_env=reload_config)
    grok_client = GrokClient(config.grok_api_key)
    mcp_client = MCPClient(config.mcp_server_url)
    chat_history = ChatHistory()
    return grok_client, mcp_client, chat_history

def main():
    st.title("🖥️ Andela Customer Support")
    st.markdown("Ask me anything about our monitors, printers, and other computer products!")
    
    # Initialize session ID
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    
    # Initialize authentication state
    if "authenticated_customer" not in st.session_state:
        st.session_state.authenticated_customer = None
    
    # Initialize clients
    try:
        grok_client, mcp_client, chat_history = get_clients()
    except ValueError as e:
        st.error(f"Configuration Error: {str(e)}")
        st.info("💡 Please set the GROK_API_KEY environment variable to use the chatbot.")
        st.code("export GROK_API_KEY='your-api-key'", language="bash")
        st.stop()
    except Exception as e:
        st.error(f"Failed to initialize clients: {str(e)}")
        st.stop()
    
    # Load chat history from storage
    if "messages" not in st.session_state:
        stored_history = chat_history.load_history(st.session_state.session_id)
        if stored_history:
            st.session_state.messages = stored_history
        else:
            st.session_state.messages = []
            welcome_msg = {
                "role": "assistant",
                "content": "Hello! I'm your customer support assistant. How can I help you today?"
            }
            st.session_state.messages.append(welcome_msg)
            chat_history.save_message(
                st.session_state.session_id,
                "assistant",
                welcome_msg["content"]
            )
    
    # Display chat history
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
    
    # Sidebar for session management
    with st.sidebar:
        st.header("Session Management")
        st.write(f"Session ID: `{st.session_state.session_id[:8]}...`")
        
        if st.button("Clear Chat History"):
            chat_history.clear_history(st.session_state.session_id)
            st.session_state.messages = []
            st.session_state.session_id = str(uuid.uuid4())
            st.rerun()
        
        st.divider()
        st.header("Chat History")
        st.write(f"Total messages: {len(st.session_state.messages)}")
        
        st.divider()
        st.header("Configuration")
        # Show current API key status (masked)
        try:
            config = Config()
            if config.grok_api_key:
                masked_key = config.grok_api_key[:10] + "..." + config.grok_api_key[-4:] if len(config.grok_api_key) > 14 else "***"
                st.success(f"✅ GROK_API_KEY loaded: {masked_key}")
            else:
                st.error("❌ GROK_API_KEY not found")
        except Exception as e:
            st.error(f"❌ Config Error: {str(e)}")
        
        # Show authentication statusGe
        if st.session_state.authenticated_customer:
            st.divider()
            st.header("Authentication")
            st.success(f"✅ Authenticated as: {st.session_state.authenticated_customer.get('email', 'Unknown')}")
            if st.button("Logout"):
                st.session_state.authenticated_customer = None
                st.rerun()
        
    
    # Chat input
    if prompt := st.chat_input("Type your message here..."):
        # Add user message to chat
        user_msg = {"role": "user", "content": prompt}
        st.session_state.messages.append(user_msg)
        chat_history.save_message(st.session_state.session_id, "user", prompt)
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Get response with loading indicators
        with st.chat_message("assistant"):
            # Create placeholder for streaming-like effect
            message_placeholder = st.empty()
            
            # Show initial loading state
            with message_placeholder.container():
                with st.spinner("🤔 Thinking..."):
                    st.info("Processing your request...")
            
            try:
                # Process query with progress updates
                response = process_user_query(prompt, grok_client, mcp_client, message_placeholder)
                
                # Display final response
                message_placeholder.markdown(response)
                
                # Save assistant response
                assistant_msg = {"role": "assistant", "content": response}
                st.session_state.messages.append(assistant_msg)
                chat_history.save_message(st.session_state.session_id, "assistant", response)
            except Exception as e:
                import traceback
                error_msg = f"Sorry, I encountered an error: {str(e)}"
                message_placeholder.error(error_msg)
                with st.expander("Error Details"):
                    st.code(traceback.format_exc())
                error_msg_dict = {"role": "assistant", "content": error_msg}
                st.session_state.messages.append(error_msg_dict)
                chat_history.save_message(st.session_state.session_id, "assistant", error_msg)

def process_user_query(query: str, grok_client: GrokClient, mcp_client: MCPClient, message_placeholder) -> str:
    """Process user query by checking MCP server and generating response with Grok"""
    
    # Update loading status
    with message_placeholder.container():
        st.info("🔍 Analyzing your query...")
    
    # Check if query contains authentication info
    email, pin = mcp_client._extract_credentials(query)
    
    # Update authentication state if credentials found
    if email and pin:
        st.session_state.authenticated_customer = {
            "email": email,
            "pin": pin
        }
        with message_placeholder.container():
            st.success(f"✅ Authenticated as {email}")
    
    # Use authenticated customer if available
    authenticated_email = None
    authenticated_pin = None
    if st.session_state.authenticated_customer:
        authenticated_email = st.session_state.authenticated_customer.get("email")
        authenticated_pin = st.session_state.authenticated_customer.get("pin")
    
    # Only query MCP if it looks like we need customer/product data (faster)
    mcp_context = ""
    
    # Quick check: only query MCP if query contains email, PIN, or product-related keywords
    needs_mcp = any(keyword in query.lower() for keyword in [
        "@", "pin", "customer", "order", "product", "monitor", "printer", 
        "laptop", "keyboard", "mouse", "accessory", "purchase", "buy", "bought"
    ]) or authenticated_email is not None
    
    if needs_mcp:
        with message_placeholder.container():
            st.info("🔌 Querying product database...")
        
        try:
            # Use authenticated credentials if available, otherwise use query
            mcp_query = query
            if authenticated_email and authenticated_pin:
                # Add authentication info to query for MCP
                mcp_query = f"{query} [AUTHENTICATED: email={authenticated_email}, pin={authenticated_pin}]"
            
            # Use very short timeout for MCP (2 seconds max)
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(mcp_client.query, mcp_query)
                try:
                    mcp_data = future.result(timeout=2)  # 2 second timeout
                    if mcp_data:
                        mcp_context = f"\n\nRelevant information from our database:\n{mcp_data}"
                        with message_placeholder.container():
                            st.success("✅ Retrieved data from database")
                except concurrent.futures.TimeoutError:
                    # Skip MCP if it takes too long
                    with message_placeholder.container():
                        st.warning("⚠️ Database query timed out, continuing without it...")
                except Exception:
                    # Skip MCP on any error
                    with message_placeholder.container():
                        st.warning("⚠️ Could not query database, continuing...")
        except Exception:
            # Continue without MCP data
            pass
    
    # Build prompt for Grok with authentication context
    auth_context = ""
    if authenticated_email:
        auth_context = f"\n\nIMPORTANT: The customer is already authenticated with email: {authenticated_email}. You do NOT need to ask for email and PIN again. Use this authentication to access their purchase history, orders, and account information."
    
    system_prompt = f"""You are a helpful customer support assistant for a company that sells computer products 
    including monitors, printers, keyboards, mice, laptops, and other computer accessories. 
    
    Important capabilities:
    - Customers can authenticate using their email and PIN number
    - You have access to product databases and customer information through the MCP server
    - Be friendly, professional, and helpful
    - If you receive customer information from the database, use it to provide personalized assistance
    - If you don't have specific information about a product, suggest that the customer contact support for more details
    - When customers ask about products, try to provide helpful information based on what's available in the database
    - If a customer is already authenticated, use their authentication to access their account information without asking for credentials again
    - When a customer asks about their purchases, orders, or account, use the authenticated session to retrieve this information{auth_context}"""
    
    user_prompt = f"{query}{mcp_context}"
    
    # Get response from Grok with loading indicator
    with message_placeholder.container():
        with st.spinner("🤖 Generating response..."):
            response = grok_client.chat(system_prompt, user_prompt)
    
    return response

if __name__ == "__main__":
    main()

