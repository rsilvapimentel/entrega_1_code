import configparser

config = configparser.ConfigParser()
config.read([".ini", "config.ini"])  # <-- lee .ini o config.ini

HOST = config.get("grpc", "host", fallback="0.0.0.0")
PORT = config.getint("grpc", "port", fallback=50051)

# Para el cliente, convierte 0.0.0.0 / [::] a localhost
CLIENT_HOST = "127.0.0.1" if HOST in ("0.0.0.0", "[::]") else HOST
