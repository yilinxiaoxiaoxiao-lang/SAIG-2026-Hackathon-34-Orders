"""Start the local enterprise workspace without replacing an occupied listener."""
import http.client
import json
import os
import socket

HOST="127.0.0.1"

def choose_port():
    for port in (8027,18027):
        check=http.client.HTTPConnection(HOST,port,timeout=1)
        try:
            check.request("GET","/api/health")
            response=check.getresponse()
            if response.status!=200 or json.loads(response.read(2048)).get("service")!="order_27_quote":
                continue
            if response.getheader("X-Quote-Review")=="required":
                return port,True
        except ConnectionRefusedError:
            pass
        except (OSError,ValueError,AttributeError,http.client.HTTPException):
            continue
        finally:
            check.close()
        try:
            with socket.socket() as probe:
                probe.bind((HOST,port))
            return port,False
        except OSError:
            continue
    raise SystemExit("8027 和 18027 均已占用，请检查本机服务。")

if __name__=="__main__":
    port,active=choose_port()
    url=f"http://{HOST}:{port}/"
    print(f"企业版工作台  {url}",flush=True)
    if active:
        print("服务已在运行，请在浏览器打开上方网址。")
    else:
        os.environ["QUOTE_PORT"]=str(port)
        import uvicorn
        from app import app
        uvicorn.run(app,host=HOST,port=port)
