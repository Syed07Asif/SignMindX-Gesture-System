import codecs

path = r'd:\signmindxfinal\ui\configuration_page.py'
with codecs.open(path, 'r', 'utf-8') as f:
    lines = f.readlines()

for i in range(1, len(lines)):
    if 'setProperty(' in lines[i]:
        prev_indent = len(lines[i-1]) - len(lines[i-1].lstrip(' \t'))
        if prev_indent > 0:
            lines[i] = (' ' * prev_indent) + lines[i].lstrip(' \t')

with codecs.open(path, 'w', 'utf-8') as f:
    f.writelines(lines)
print("Formatting complete")
