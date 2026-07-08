"""最简单的文件服务器，避免目录切换问题"""
from http.server import HTTPServer, SimpleHTTPRequestHandler
import os

os.chdir(r"C:\Users\kalun\Desktop\2025GongChuang_AGV-main")
print("Serving from:", os.getcwd())
print("Files:", [f for f in os.listdir(".") if f.endswith(".html")])
HTTPServer(("0.0.0.0", 8080), SimpleHTTPRequestHandler).serve_forever()
