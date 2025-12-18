import json
import os
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path

class ChatHistory:
    """Manages chat history storage and retrieval"""
    
    def __init__(self, storage_dir: str = "chat_history"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(exist_ok=True)
    
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session"""
        return self.storage_dir / f"session_{session_id}.json"
    
    def save_message(self, session_id: str, role: str, content: str, metadata: Optional[Dict] = None):
        """
        Save a message to chat history
        
        Args:
            session_id: Unique session identifier
            role: 'user' or 'assistant'
            content: Message content
            metadata: Optional metadata (timestamp, etc.)
        """
        file_path = self._get_session_file(session_id)
        
        # Load existing history
        history = self.load_history(session_id)
        
        # Add new message
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        }
        
        if metadata:
            message.update(metadata)
        
        history.append(message)
        
        # Save to file
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2, ensure_ascii=False)
    
    def load_history(self, session_id: str) -> List[Dict]:
        """
        Load chat history for a session
        
        Args:
            session_id: Unique session identifier
            
        Returns:
            List of messages
        """
        file_path = self._get_session_file(session_id)
        
        if not file_path.exists():
            return []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return []
    
    def get_all_sessions(self) -> List[str]:
        """Get list of all session IDs"""
        if not self.storage_dir.exists():
            return []
        
        sessions = []
        for file in self.storage_dir.glob("session_*.json"):
            session_id = file.stem.replace("session_", "")
            sessions.append(session_id)
        
        return sessions
    
    def clear_history(self, session_id: str):
        """Clear chat history for a session"""
        file_path = self._get_session_file(session_id)
        if file_path.exists():
            file_path.unlink()

