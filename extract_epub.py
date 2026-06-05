"""
提取 EPUB 文字内容到 markdown
"""
import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import re
import os

EPUB_PATH = r"D:\Mistery趋势交易法.epub"
OUTPUT_DIR = "mistery_book"
os.makedirs(OUTPUT_DIR, exist_ok=True)

book = epub.read_epub(EPUB_PATH)

print(f"EPUB title: {book.get_metadata('DC', 'title')}")
print(f"EPUB creator: {book.get_metadata('DC', 'creator')}")

all_text = []
total_size = 0

for i, item in enumerate(book.get_items_of_type(ebooklib.ITEM_DOCUMENT)):
    content = item.get_content().decode('utf-8', errors='ignore')
    soup = BeautifulSoup(content, 'html.parser')
    
    # Remove script and style
    for tag in soup(['script', 'style', 'nav']):
        tag.decompose()
    
    text = soup.get_text(separator='\n')
    # Clean up
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    
    if len(text.strip()) > 50:  # Skip near-empty pages
        # Save individual chapter
        fname = f"{OUTPUT_DIR}/ch_{i:04d}.txt"
        with open(fname, 'w', encoding='utf-8') as f:
            f.write(text)
        
        all_text.append(text)
        total_size += len(text)
        print(f"  Ch {i}: {len(text):,} chars -> {fname}")

# Save full combined
full_text = '\n\n---NEW CHAPTER---\n\n'.join(all_text)
full_path = f"{OUTPUT_DIR}/full_text.txt"
with open(full_path, 'w', encoding='utf-8') as f:
    f.write(full_text)

print(f"\nTotal: {len(all_text)} chapters, {total_size:,} chars")
print(f"Full text: {full_path}")

# Print TOC/Structure
print("\n=== BOOK STRUCTURE ===")
# First 200 chars of each chapter
for i, ch in enumerate(all_text):
    preview = ch[:150].replace('\n', ' ').strip()
    print(f"\n[Ch {i}] ({len(ch):,} chars)")
    print(f"  {preview}...")
