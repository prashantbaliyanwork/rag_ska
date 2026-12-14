# Read the file
with open('src/db/session_store.py', 'r') as f:
    lines = f.readlines()

# Find and replace the SessionModel class
new_lines = []
in_session_model = False
for i, line in enumerate(lines):
    if 'class SessionModel(Base):' in line:
        in_session_model = True
        new_lines.append(line)
        continue
    
    if in_session_model and '__tablename__' in line:
        new_lines.append(line)
        new_lines.append('\n')
        new_lines.append('    id = Column(Integer, primary_key=True, autoincrement=True)\n')
        new_lines.append('    session_id = Column(String(36), nullable=False, unique=True, index=True)\n')
        new_lines.append('    api_key_id = Column(Integer, nullable=True)\n')
        new_lines.append('    role = Column(String(50), nullable=False, index=True)\n')
        new_lines.append('    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)\n')
        new_lines.append('    last_activity = Column(DateTime, nullable=False, default=datetime.utcnow)\n')
        new_lines.append('    is_active = Column(Boolean, nullable=False, default=True, index=True)\n')
        new_lines.append('    session_metadata = Column("metadata", JSON, nullable=True)  # Map to "metadata" column\n')
        new_lines.append('    conversation_history = Column(JSON, nullable=True, default=list)\n')
        # Skip lines until __table_args__
        while i < len(lines) - 1:
            i += 1
            if '__table_args__' in lines[i]:
                new_lines.append(lines[i])
                in_session_model = False
                break
        continue
    
    if not in_session_model or '__table_args__' not in lines[max(0, i-1)]:
        if not (in_session_model and ('session_id' in line or 'role' in line or 'created_at' in line or 
                'last_' in line or 'is_active' in line or 'metadata' in line)):
            new_lines.append(line)

# Write back
with open('src/db/session_store.py', 'w') as f:
    f.writelines(new_lines)

print("Fixed session_store.py with metadata column mapping")
