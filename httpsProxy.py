import socket
import ssl
import threading

# 代理监听地址
LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 8443
CERT_FILE = r"./rsa-domain.crt"
KEY_FILE = r"./rsa-domain.key"

def tunnel(src: socket.socket, dst: socket.socket):
    """双向转发数据"""
    try:
        while True:
            data = src.recv(1024*10)
            if not data:
                break
            dst.sendall(data)
    except Exception:
        pass
    finally:
        try:
            src.close()
        except:
            pass
        try:
            dst.close()
        except:
            pass

def handle_client(conn: ssl.SSLSocket):
    try:
        # 在 TLS 内部读取客户端请求（CONNECT 指令）
        req = b""
        while True:
            line = conn.recv(1024)
            if not line:
                return
            req += line
            if req.endswith(b"\r\n\r\n"):
                break
        first_line = req.split(b"\r\n")[0]
        method, target, proto = first_line.split()
        if method != b"CONNECT":
            conn.send(b"HTTP/1.1 400 Bad Request\r\n\r\n")
            return

        host_port = target.decode("ascii")
        host, port_str = host_port.split(":")
        port = int(port_str)

        # 代理连接目标服务器
        remote_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        remote_sock.connect((host, port))

        # 回复客户端：隧道建立成功
        conn.send(b"HTTP/1.1 200 Connection established\r\n\r\n")

        # 双向转发
        t1 = threading.Thread(target=tunnel, args=(conn, remote_sock), daemon=True)
        t2 = threading.Thread(target=tunnel, args=(remote_sock, conn), daemon=True)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

    except Exception as e:
        print("err:", e)
    finally:
        try:
            conn.close()
        except:
            pass

def main():
    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    raw_sock.bind((LISTEN_HOST, LISTEN_PORT))
    raw_sock.listen(128)

    # 包装成 TLS 套接字，也就是 HTTPS 代理
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)

    print(f"HTTPS proxy running on https://{LISTEN_HOST}:{LISTEN_PORT}")
    while True:
        client_sock, addr = raw_sock.accept()
        try:
            ssl_conn = context.wrap_socket(client_sock, server_side=True)
            threading.Thread(target=handle_client, args=(ssl_conn,), daemon=True).start()
        except Exception as e:
            print("tls handshake fail:", e)
            client_sock.close()

if __name__ == "__main__":
    main()
