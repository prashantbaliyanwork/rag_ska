import re

# Read the file
with open('src/db/session_store.py', 'r') as f:
    content = f.read()

# Replace last_accessed_at with last_activity
content = content.replace('last_accessed_at', 'last_activity')

# Replace session_metadata with metadata  
content = content.replace('session_metadata', 'metadata')

# Add api_key_id and id columns to SessionModel
session_model_pattern = r'(class SessionModel\(Base\):.*?__tablename__ = "sessions"\s+)(session_id.*?)(__table_args__)'
replacement = r'\1id = Column(Integer, primary_key=True, autoincrement=True)\n    api_key_id = Column(Integer, nullable=True)\n    \2\3'
content = re.sub(session_model_pattern, replacement, content, flags=re.DOTALL)

# Update session_id to not be primary key
content = content.replace('session_id = Column(String(255), primary_key=True, index=True)', 
                         'session_id = Column(String(36), nullable=False, unique=True, index=True)')

# Replace conversation_history column name
content = content.replace('conversation_history', 'conversation_history')  # Already correct

# Write back
with open('src/db/session_store.py', 'w') as f:
    f.write(content)

print("Fixed session_store.py")
