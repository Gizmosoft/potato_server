import os
import socket
import mimetypes
from pathlib import Path

class PotatoHTTPServer:
    def __init__(self, host='127.0.0.1', port=8082, root_dir='./public'):
        self.host = host
        self.port = port
        self.root_dir = Path(root_dir).resolve()

    def start(self):
        # Create TCP socket
        '''
            create a new socket object with AF_INET/AF_INET6 - IPv4/IPv6 addresses
            SOCK_STREAM/SOCK_DGRAM - TCP vs UDP
            creates a TCP socket that works with IPv4 addresses
        '''
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        '''
            set socket option to the created socket object
            SOL_SOCKET - this option applies to SOCKET level and not TCP/IP specific
            SO_REUSEADDR - value set as 1 or 0 - allows immediate address reuse after stopping
        '''
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        # Bind to address and port
        server_socket.bind((self.host, self.port))

        # Listen for connections (backlog of 5)
        server_socket.listen(5)
        print(f"Server listening on {self.host}:{self.port}")
        print(f"Serving files from: {self.root_dir}")
        
        try:
            while True:
                # Accept client connection
                client_socket, client_address = server_socket.accept()
                print(f"\nConnection from {client_address}")
                
                # Handle the request
                self.handle_request(client_socket)
                
        except KeyboardInterrupt:
            print("\nShutting down server...")
        finally:
            server_socket.close()

    def handle_request(self, client_socket):
        try:
            # Read request data
            '''
                Receive data from the socket in a fixed buffer size of 4KB
                Recieve everything in a loop and decode it
            '''
            request_data = b''
            while True:
                chunk = client_socket.recv(4096)
                if not chunk:
                    break  # Connection closed
                
                request_data += chunk
                
                # Check if we've received complete headers (ends with \r\n\r\n)
                if b'\r\n\r\n' in request_data:
                    break  # Got complete request
            request_string = request_data.decode('utf-8')

            if not request_data:
                return
            
            # Parse request
            request = self.parse_request(request_string)
            print(f"Request: {request['method']} {request['path']}")
            
            # Generate response
            if request['method'] in ['GET', 'HEAD']:
                response = self.handle_static_file(request)
            else:
                response = self.build_response(405, 'Method Not Allowed', 
                                              b'Method not allowed')
            
            # Send response
            client_socket.sendall(response)
            
        except Exception as e:
            print(f"Error handling request: {e}")
            error_response = self.build_response(500, 'Internal Server Error',
                                                 b'Internal server error')
            client_socket.sendall(error_response)
        finally:
            client_socket.close()

    def parse_request(self, request_data):
        """Parse HTTP request into components"""
        lines = request_data.split('\r\n')
        
        # Parse request line
        request_line = lines[0].split()
        method = request_line[0]
        path = request_line[1]
        version = request_line[2] if len(request_line) > 2 else 'HTTP/1.1'
        
        # Parse headers
        headers = {}
        for line in lines[1:]:
            if ':' in line:
                key, value = line.split(':', 1)
                headers[key.strip().lower()] = value.strip()
        
        return {
            'method': method,
            'path': path,
            'version': version,
            'headers': headers
        }

    def handle_static_file(self, request):
        """Serve static files from root directory"""
        # Clean up path and prevent directory traversal
        path = request['path']
        if path == '/':
            path = '/index.html'
        
        # Remove query string if present
        path = path.split('?')[0]
        
        # Build file path
        file_path = (self.root_dir / path.lstrip('/')).resolve()
        
        # Security check: ensure file is within root directory
        if not str(file_path).startswith(str(self.root_dir)):
            return self.build_response(403, 'Forbidden', b'Access denied')
        
        # Check if file exists
        if not file_path.exists():
            return self.build_response(404, 'Not Found', b'File not found')
        
        # Check if it's a file
        if not file_path.is_file():
            return self.build_response(403, 'Forbidden', b'Not a file')
        
        # Read file content
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
        except Exception as e:
            return self.build_response(500, 'Internal Server Error',
                                      b'Error reading file')
        
        # Determine content type
        content_type = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
        
        # For HEAD requests, don't include body
        body = content if request['method'] == 'GET' else b''
        
        return self.build_response(200, 'OK', body, content_type, len(content))

    def build_response(self, status_code, reason, body, content_type='text/plain', content_length=None):
        """Build HTTP response"""
        if content_length is None:
            content_length = len(body)
        
        # Status line
        response = f"HTTP/1.1 {status_code} {reason}\r\n"
        
        # Headers
        response += f"Content-Type: {content_type}\r\n"
        response += f"Content-Length: {content_length}\r\n"
        response += "Connection: close\r\n"
        response += "\r\n"
        
        # Convert headers to bytes and add body
        return response.encode('utf-8') + body


if __name__ == '__main__':
    # Create a public directory if it doesn't exist
    os.makedirs('./public', exist_ok=True)

    # Create a sample index.html if it doesn't exist
    index_path = Path('./public/index.html')
    if not index_path.exists():
        with open(index_path, 'w') as f:
            f.write('''<!DOCTYPE html>
                        <html>
                        <head>
                            <title>Potato Server</title>
                        </head>
                        <body>
                            <h1>Welcome to the Potato Server!</h1>
                            <p>This server supports GET and HEAD methods for static content.</p>
                        </body>
                        </html>'''
                    )
    # Start server
    print("Starting HTTP Server...")
    server = PotatoHTTPServer(host='127.0.0.1', port=8082, root_dir='./public')
    server.start()