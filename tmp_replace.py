import os

path = r'd:\signmindxfinal\ui\configuration_page.py'
with open(path, 'r', encoding='utf-8') as f:
    c = f.read()

# Danger buttons
c = c.replace('delete_btn = QPushButton("Delete")', 'delete_btn = QPushButton("Delete")\n                delete_btn.setProperty("class", "danger")')
c = c.replace('del_btn = QPushButton("Delete")', 'del_btn = QPushButton("Delete")\n                del_btn.setProperty("class", "danger")')
c = c.replace('del_btn = QPushButton("Delete Context")', 'del_btn = QPushButton("Delete Context")\n                del_btn.setProperty("class", "danger")')
c = c.replace('remove_btn = QPushButton("Remove Selected")', 'remove_btn = QPushButton("Remove Selected")\n        remove_btn.setProperty("class", "danger")')
c = c.replace('clear_btn = QPushButton("Clear Sequence")', 'clear_btn = QPushButton("Clear Sequence")\n        clear_btn.setProperty("class", "danger")')

# Primary buttons
c = c.replace('self.chain_save_btn = QPushButton("Create Chain")', 'self.chain_save_btn = QPushButton("Create Chain")\n        self.chain_save_btn.setProperty("class", "primary")')
c = c.replace('save_ctx_btn = QPushButton("Add Context")', 'save_ctx_btn = QPushButton("Add Context")\n        save_ctx_btn.setProperty("class", "primary")')
c = c.replace('add_btn = QPushButton("Add Gesture")', 'add_btn = QPushButton("Add Gesture")\n        add_btn.setProperty("class", "primary")')

with open(path, 'w', encoding='utf-8') as f:
    f.write(c)

print("Replaced!")
