"""Literal search/replace in a text file (all occurrences): python tools/jsonsub.py FILE OLD NEW
Safe replacement for sed -i on our JSON/route files (keeps encoding and line endings)."""
import sys
p, old, new = sys.argv[1:4]
s = open(p, encoding='utf-8', newline='').read()
n = s.count(old)
open(p, 'w', encoding='utf-8', newline='').write(s.replace(old, new))
print('%d replaced' % n)
