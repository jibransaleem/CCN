import hashlib
import os
import socket
import threading
import time
from datetime import datetime
from typing import Optional, Tuple
from banner import (
    display_welcome_banner,
    display_project_info,
    display_security_info,
    display_startup_sequence,
    show_connection_banner
)

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from rich.live import Live
from rich.layout import Layout
from rich.text import Text
from rich.align import Align
from rich import box

# ==============================================================================
# CONFIGURATION - MODIFY FOR YOUR LAN SETUP
# ==============================================================================
BUFFER_SIZE = 4096
FILE_LISTEN_PORT = 9999  # User A listens for incoming files
FILE_PEER_PORT = 9998    # User A sends files to User B
MSG_LISTEN_PORT = 5500   # User A listens for incoming messages
MSG_PEER_PORT = 5501     # User A sends messages to User B

RECEIVED_DIR = "received_files_B"
MESSAGES_DIR = "messages_B"
os.makedirs(RECEIVED_DIR, exist_ok=True)
os.makedirs(MESSAGES_DIR, exist_ok=True)

HEADER = 64
FORMAT = "utf-8"

console = Console()
PEER_IP = "192.168.1.103"  # IP address of User A
# ==============================================================================
# GLOBAL STATE
# ==============================================================================
class AppState:
    def __init__(self):
        # RSA key pair for this user
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public_key = self.private_key.public_key()
        
        # Peer's public key (received during handshake)
        self.peer_public_key = None
        
        # Message connection (persistent for sending)
        self.msg_connection: Optional[socket.socket] = None
        
        # Connection status
        self.connected = False
        
        # Auto-connect attempt flag
        self.auto_connect_attempted = False
        
        # Statistics
        self.messages_sent = 0
        self.messages_received = 0
        self.files_sent = 0
        self.files_received = 0

state = AppState()

# ==============================================================================
# UTILITY FUNCTIONS
# ==============================================================================
def print_banner():
    """Display application banner."""
    banner_text = Text()
    banner_text.append("🔐 SECURE P2P CHAT & FILE TRANSFER\n", style="bold cyan")
    banner_text.append("RSA-2048 + AES-256 + SHA-256 Message Integrity\n", style="yellow")
    banner_text.append("User B", style="bold magenta")
    
    info_table = Table(show_header=False, box=box.ROUNDED, border_style="magenta")
    info_table.add_column(style="magenta", width=25)
    info_table.add_column(style="white")
    
    info_table.add_row("📥 Message Listen Port:", f"{MSG_LISTEN_PORT}")
    info_table.add_row("📥 File Listen Port:", f"{FILE_LISTEN_PORT}")
    info_table.add_row("🎯 Peer IP:", f"{PEER_IP}")
    info_table.add_row("📤 Peer Message Port:", f"{MSG_PEER_PORT}")
    info_table.add_row("📤 Peer File Port:", f"{FILE_PEER_PORT}")
    
    console.print(Panel(Align.center(banner_text), border_style="magenta", padding=(1, 2)))
    console.print(info_table)
    console.print()

def log(message: str, level="INFO"):
    """Thread-safe logging with rich formatting."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    
    styles = {
        "INFO": ("ℹ️", "cyan"),
        "SUCCESS": ("✅", "green"),
        "ERROR": ("❌", "red"),
        "RECV": ("📨", "blue"),
        "SEND": ("📤", "yellow"),
        "FILE": ("📎", "magenta"),
        "WARNING": ("⚠️", "orange1"),
        "HASH": ("🔒", "green")
    }
    
    icon, color = styles.get(level, ("  ", "white"))
    console.print(f"[dim]{timestamp}[/dim] {icon} [{color}]{message}[/{color}]")

def save_message_log(sender: str, content: str, msg_type="text", verified=True):
    """Save message to chat history file."""
    log_file = os.path.join(MESSAGES_DIR, "chat_history.txt")
    with open(log_file, "a", encoding="utf-8") as f:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        verify_status = "✓ VERIFIED" if verified else "✗ FAILED"
        f.write(f"[{timestamp}] {sender} ({msg_type}) [{verify_status}]: {content}\n")

def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hash of data."""
    return hashlib.sha256(data).hexdigest()

def human_size(size_bytes: int) -> str:
    """Convert bytes to human-readable format."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024**2:
        return f"{size_bytes/1024:.2f} KB"
    elif size_bytes < 1024**3:
        return f"{size_bytes/(1024**2):.2f} MB"
    else:
        return f"{size_bytes/(1024**3):.2f} GB"

# ==============================================================================
# SOCKET HELPERS
# ==============================================================================
def recvall(sock: socket.socket, n: int) -> Optional[bytes]:
    """Receive exactly n bytes from socket."""
    data = b""
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

def send_public_key(sock: socket.socket, pub_key: rsa.RSAPublicKey):
    """Send RSA public key over socket."""
    pem = pub_key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    header = str(len(pem)).ljust(HEADER).encode(FORMAT)
    sock.sendall(header + pem)

def recv_public_key(sock: socket.socket) -> Optional[rsa.RSAPublicKey]:
    """Receive RSA public key from socket."""
    header = recvall(sock, HEADER)
    if not header:
        return None
    length = int(header.decode(FORMAT).strip())
    pem = recvall(sock, length)
    if not pem:
        return None
    return serialization.load_pem_public_key(pem)

# ==============================================================================
# MESSAGE ENCRYPTION & DECRYPTION WITH SHA-256 INTEGRITY
# ==============================================================================
def encrypt_message(plaintext: str, peer_pub_key: rsa.RSAPublicKey) -> Tuple[bytes, bytes, str]:
    """
    Encrypt message using AES-256 (via Fernet) with SHA-256 integrity check.
    Returns: (encrypted_aes_key, encrypted_message, message_hash)
    """
    # Compute SHA-256 hash of plaintext for integrity verification
    msg_hash = compute_sha256(plaintext.encode(FORMAT))
    
    # Generate random AES key
    aes_key = Fernet.generate_key()
    
    # Encrypt the message with AES
    cipher = Fernet(aes_key)
    encrypted_msg = cipher.encrypt(plaintext.encode(FORMAT))
    
    # Encrypt the AES key with peer's RSA public key
    encrypted_key = peer_pub_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    
    return encrypted_key, encrypted_msg, msg_hash

def decrypt_message(encrypted_key: bytes, encrypted_msg: bytes, received_hash: str, private_key) -> Tuple[Optional[str], bool]:
    """
    Decrypt message using RSA + AES and verify SHA-256 integrity.
    Returns: (plaintext, integrity_verified)
    """
    try:
        # Decrypt the AES key using our RSA private key
        aes_key = private_key.decrypt(
            encrypted_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        # Decrypt the message with AES
        cipher = Fernet(aes_key)
        plaintext = cipher.decrypt(encrypted_msg).decode(FORMAT)
        
        # Verify message integrity
        computed_hash = compute_sha256(plaintext.encode(FORMAT))
        integrity_verified = (computed_hash == received_hash)
        
        return plaintext, integrity_verified
        
    except Exception as e:
        log(f"Decryption error: {e}", "ERROR")
        return None, False

# ==============================================================================
# FILE TRANSFER
# ==============================================================================
def send_file(file_path: str) -> Tuple[bool, str]:
    """Send file to peer with SHA-256 integrity check."""
    if not os.path.exists(file_path):
        return False, "File not found"
    
    try:
        start_time = time.time()
        
        with console.status("[yellow]Connecting to peer...[/yellow]", spinner="dots"):
            sock = socket.create_connection((PEER_IP, FILE_PEER_PORT), timeout=10)
        
        # Read file and compute hash
        with open(file_path, "rb") as f:
            file_data = f.read()
        
        file_hash = compute_sha256(file_data)
        file_name = os.path.basename(file_path)
        file_size = len(file_data)
        
        # Send metadata: filename length + filename
        sock.send(len(file_name.encode()).to_bytes(4, "big"))
        sock.send(file_name.encode())
        
        # Send file size
        sock.send(file_size.to_bytes(8, "big"))
        
        # Send SHA-256 hash
        sock.send(file_hash.encode())
        
        # Send file data with progress
        sent = 0
        while sent < file_size:
            chunk = file_data[sent:sent + BUFFER_SIZE]
            sock.sendall(chunk)
            sent += len(chunk)
        
        sock.close()
        
        elapsed = time.time() - start_time
        speed = file_size / elapsed if elapsed > 0 else 0
        
        state.files_sent += 1
        
        log(f"File sent: {file_name} ({human_size(file_size)}) in {elapsed:.2f}s ({human_size(int(speed))}/s)", "FILE")
        save_message_log("User B", f"FILE: {file_name}", "file")
        
        return True, f"File sent successfully"
        
    except Exception as e:
        return False, f"File send error: {e}"

def receive_files_server():
    """Background server to receive incoming files."""
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", FILE_LISTEN_PORT))
        server.listen(5)
        log(f"File server listening on port {FILE_LISTEN_PORT}", "INFO")
        
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_file_reception, args=(conn, addr), daemon=True).start()
            
    except Exception as e:
        log(f"File server error: {e}", "ERROR")

def handle_file_reception(conn: socket.socket, addr):
    """Handle incoming file from peer."""
    try:
        start_time = time.time()
        
        # Receive filename
        name_len = int.from_bytes(conn.recv(4), "big")
        file_name = conn.recv(name_len).decode()
        
        # Receive file size
        file_size = int.from_bytes(conn.recv(8), "big")
        
        # Receive SHA-256 hash
        received_hash = conn.recv(64).decode()
        
        log(f"Receiving file: {file_name} ({human_size(file_size)})", "FILE")
        
        # Receive file data
        file_path = os.path.join(RECEIVED_DIR, file_name)
        received = 0
        file_data = b""
        
        while received < file_size:
            chunk = conn.recv(min(BUFFER_SIZE, file_size - received))
            if not chunk:
                break
            file_data += chunk
            received += len(chunk)
        
        # Verify integrity
        computed_hash = compute_sha256(file_data)
        
        if computed_hash == received_hash:
            with open(file_path, "wb") as f:
                f.write(file_data)
            
            elapsed = time.time() - start_time
            speed = file_size / elapsed if elapsed > 0 else 0
            
            state.files_received += 1
            
            log(f"✅ File received & verified: {file_name} (SHA-256 ✓)", "SUCCESS")
            log(f"Saved to: {file_path}", "FILE")
            save_message_log("User A", f"FILE: {file_name}", "file", verified=True)
        else:
            log(f"File integrity check FAILED for {file_name}", "ERROR")
            log(f"Expected: {received_hash[:32]}...", "ERROR")
            log(f"Got: {computed_hash[:32]}...", "ERROR")
            save_message_log("User A", f"FILE: {file_name}", "file", verified=False)
        
    except Exception as e:
        log(f"File reception error: {e}", "ERROR")
    finally:
        conn.close()

# ==============================================================================
# MESSAGE SENDING & RECEIVING WITH INTEGRITY VERIFICATION
# ==============================================================================
def connect_to_peer(silent=False) -> bool:
    """Establish outgoing connection to peer for sending messages."""
    try:
        if not silent:
            with console.status(f"[cyan]Connecting to peer at {PEER_IP}:{MSG_PEER_PORT}...[/cyan]", spinner="dots"):
                sock = socket.create_connection((PEER_IP, MSG_PEER_PORT), timeout=5)
        else:
            sock = socket.create_connection((PEER_IP, MSG_PEER_PORT), timeout=5)
        
        # Exchange public keys
        send_public_key(sock, state.public_key)
        peer_key = recv_public_key(sock)
        
        if not peer_key:
            sock.close()
            return False
        
        state.peer_public_key = peer_key
        state.msg_connection = sock
        state.connected = True
        state.auto_connect_attempted = True
        
        log("Connected! Key exchange complete 🔑", "SUCCESS")
        return True
        
    except Exception as e:
        if not silent:
            log(f"Connection failed: {e}", "ERROR")
            log("Make sure User-A is running and IP/ports are correct", "WARNING")
        return False

def send_message(text: str, auto_connect=True) -> Tuple[bool, str]:
    """Send encrypted text message to peer with SHA-256 integrity."""
    # Try auto-connect if not connected
    if auto_connect and not state.connected and not state.auto_connect_attempted:
        log("Attempting to connect to peer...", "INFO")
        if not connect_to_peer(silent=True):
            return False, "Not connected to peer. Use /connect to establish connection."
    
    if not state.msg_connection or not state.peer_public_key:
        return False, "Not connected to peer. Use /connect to establish connection."
    
    try:
        # Encrypt message with SHA-256 hash
        enc_key, enc_msg, msg_hash = encrypt_message(text, state.peer_public_key)
        
        # Send encrypted AES key
        header = str(len(enc_key)).ljust(HEADER).encode(FORMAT)
        state.msg_connection.sendall(header + enc_key)
        
        # Send encrypted message
        header = str(len(enc_msg)).ljust(HEADER).encode(FORMAT)
        state.msg_connection.sendall(header + enc_msg)
        
        # Send SHA-256 hash
        header = str(len(msg_hash)).ljust(HEADER).encode(FORMAT)
        state.msg_connection.sendall(header + msg_hash.encode())
        
        state.messages_sent += 1
        
        # Display message in WhatsApp style (right-aligned for sent)
        timestamp = datetime.now().strftime('%H:%M')
        console.print(f"{'':>60}[magenta]{text}[/magenta] [dim]{timestamp}[/dim]")
        save_message_log("User B", text, "text", verified=True)
        
        return True, "Message sent"
        
    except Exception as e:
        state.msg_connection = None
        state.connected = False
        state.auto_connect_attempted = False
        return False, f"Send error: {e}"

def handle_incoming_message(conn: socket.socket, addr):
    """Handle incoming encrypted messages from peer with integrity verification."""
    try:
        # Exchange public keys
        peer_key = recv_public_key(conn)
        if not peer_key:
            return
        
        send_public_key(conn, state.public_key)
        
        state.peer_public_key = peer_key
        state.connected = True
        
        log("Incoming connection: Key exchange complete 🔑", "SUCCESS")
        
        # Receive messages
        while True:
            # Receive encrypted AES key
            header = recvall(conn, HEADER)
            if not header:
                break
            
            key_len = int(header.decode(FORMAT).strip())
            enc_key = recvall(conn, key_len)
            if not enc_key:
                break
            
            # Receive encrypted message
            header = recvall(conn, HEADER)
            if not header:
                break
            
            msg_len = int(header.decode(FORMAT).strip())
            enc_msg = recvall(conn, msg_len)
            if not enc_msg:
                break
            
            # Receive SHA-256 hash
            header = recvall(conn, HEADER)
            if not header:
                break
            
            hash_len = int(header.decode(FORMAT).strip())
            received_hash = recvall(conn, hash_len)
            if not received_hash:
                break
            
            received_hash = received_hash.decode()
            
            # Decrypt and verify message
            plaintext, verified = decrypt_message(enc_key, enc_msg, received_hash, state.private_key)
            
            if plaintext:
                state.messages_received += 1
                
                # Display message in WhatsApp style (left-aligned for received)
                timestamp = datetime.now().strftime('%H:%M')
                
                if verified:
                    # Message verified - display normally
                    console.print(f"[dim]{timestamp}[/dim] [blue]{plaintext}[/blue]")
                    save_message_log("User A", plaintext, "text", verified=True)
                else:
                    # Verification FAILED - show warning
                    console.print(f"[dim]{timestamp}[/dim] [red]{plaintext}[/red]")
                    console.print(f"[bold red]⚠️  WARNING: Message integrity verification FAILED![/bold red]")
                    save_message_log("User A", plaintext, "text", verified=False)
            
    except Exception as e:
        log(f"Incoming message error: {e}", "ERROR")
    finally:
        conn.close()
        if state.msg_connection == conn:
            state.connected = False

def message_server():
    """Background server to accept incoming message connections."""
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", MSG_LISTEN_PORT))
        server.listen(5)
        log(f"Message server listening on port {MSG_LISTEN_PORT}", "INFO")
        
        while True:
            conn, addr = server.accept()
            threading.Thread(target=handle_incoming_message, args=(conn, addr), daemon=True).start()
            
    except Exception as e:
        log(f"Message server error: {e}", "ERROR")

# ==============================================================================
# CLI INTERFACE
# ==============================================================================
def print_help():
    """Display available commands."""
    help_table = Table(title="📋 Available Commands", box=box.ROUNDED, border_style="magenta", show_header=True)
    help_table.add_column("Command", style="yellow", width=20)
    help_table.add_column("Description", style="white")
    
    help_table.add_row("<message>", "Send text message (auto-connects if needed)")
    help_table.add_row("/send <message>", "Send text message to peer")
    help_table.add_row("/file <path>", "Send file to peer")
    help_table.add_row("/connect", "Manually connect to peer")
    help_table.add_row("/status", "Show connection status & statistics")
    help_table.add_row("/help", "Show this help message")
    help_table.add_row("/clear", "Clear screen")
    help_table.add_row("/quit", "Exit application")
    
    console.print(help_table)
    console.print("\n[cyan]💡 TIP:[/cyan] Messages appear WhatsApp-style - yours on right (magenta), theirs on left (blue)")
    console.print("[cyan]🔒 SECURITY:[/cyan] All messages verified with SHA-256. Warning shown only if verification fails!\n")

def show_status():
    """Display connection status and statistics."""
    status_table = Table(title="📊 Connection Status & Statistics", box=box.ROUNDED, border_style="magenta")
    status_table.add_column("Property", style="magenta", width=25)
    status_table.add_column("Value", style="white")
    
    status = "[green]🟢 Connected[/green]" if state.connected else "[red]🔴 Disconnected[/red]"
    key_exchanged = "[green]Yes ✓[/green]" if state.peer_public_key else "[red]No ✗[/red]"
    
    status_table.add_row("Connection Status", status)
    status_table.add_row("Peer IP Address", f"{PEER_IP}")
    status_table.add_row("Peer Message Port", f"{MSG_PEER_PORT}")
    status_table.add_row("Peer File Port", f"{FILE_PEER_PORT}")
    status_table.add_row("Public Key Exchanged", key_exchanged)
    status_table.add_row("Messages Sent", f"{state.messages_sent}")
    status_table.add_row("Messages Received", f"{state.messages_received}")
    status_table.add_row("Files Sent", f"{state.files_sent}")
    status_table.add_row("Files Received", f"{state.files_received}")
    
    console.print(status_table)
    console.print()

def cli_interface():
    """Main CLI loop."""
    
    display_welcome_banner()
    display_project_info()
    display_security_info()
    display_startup_sequence(user_type="B")
    
    print_banner()
    
    with console.status("[cyan]Starting servers...[/cyan]", spinner="dots"):
        # Start background servers
        threading.Thread(target=message_server, daemon=True).start()
        threading.Thread(target=receive_files_server, daemon=True).start()
        time.sleep(0.5)  # Let servers initialize
    
    console.print("[green]✅ Ready![/green] Type [yellow]/help[/yellow] for commands, or just start typing messages.\n")
    
    while True:
        try:
            user_input = Prompt.ask("[bold magenta]User-B[/bold magenta]").strip()
            
            if not user_input:
                continue
            
            # Parse command
            if user_input.startswith("/"):
                parts = user_input.split(maxsplit=1)
                cmd = parts[0].lower()
                arg = parts[1] if len(parts) > 1 else ""
                
                if cmd == "/send":
                    if not arg:
                        console.print("[red]❌ Usage: /send <message>[/red]")
                    else:
                        success, msg = send_message(arg)
                        if not success:
                            console.print(f"[red]❌ {msg}[/red]")
                
                elif cmd == "/file":
                    if not arg:
                        console.print("[red]❌ Usage: /file <filepath>[/red]")
                    else:
                        success, msg = send_file(arg)
                        if not success:
                            console.print(f"[red]❌ {msg}[/red]")
                
                elif cmd == "/connect":
                    connect_to_peer()
                
                elif cmd == "/status":
                    show_status()
                
                elif cmd == "/help":
                    print_help()
                
                elif cmd == "/clear":
                    console.clear()
                    print_banner()
                
                elif cmd == "/quit" or cmd == "/exit":
                    console.print("\n[cyan]👋 Goodbye![/cyan]\n")
                    break
                
                else:
                    console.print(f"[red]❌ Unknown command: {cmd}[/red]. Type [yellow]/help[/yellow] for available commands.")
            
            else:
                # Treat as direct message
                success, msg = send_message(user_input)
                if not success:
                    console.print(f"[red]❌ {msg}[/red]")
        
        except KeyboardInterrupt:
            console.print("\n\n[cyan]👋 Goodbye![/cyan]\n")
            break
        except EOFError:
            console.print("\n\n[cyan]👋 Goodbye![/cyan]\n")
            break
        except Exception as e:
            console.print(f"[red]❌ Error: {e}[/red]")

# ==============================================================================
# MAIN
# ==============================================================================
if __name__ == "__main__":
    cli_interface()