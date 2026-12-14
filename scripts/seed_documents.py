"""Seed documents into database"""
import os
import sys
sys.path.insert(0, '/app')

from src.services.document_loader import DocumentLoader
from src.db.database import SessionLocal

def main():
    db = SessionLocal()
    loader = DocumentLoader()
    
    # Load all documents from data/sample
    sample_dir = '/app/data/sample'
    for filename in os.listdir(sample_dir):
        if filename.endswith('.txt'):
            filepath = os.path.join(sample_dir, filename)
            print(f"Loading {filename}...")
            try:
                loader.load_and_index_document(filepath, db)
                print(f"✓ Loaded {filename}")
            except Exception as e:
                print(f"✗ Error loading {filename}: {e}")
    
    db.close()
    print("Done!")

if __name__ == '__main__':
    main()
