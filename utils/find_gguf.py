import os
for root, dirs, files in os.walk(r"E:\code\bot-telegram"):
    for file in files:
        if file.endswith(".gguf"):
            print(os.path.join(root, file))
