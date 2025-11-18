import hashlib
import os
from pathlib import Path
import socket
import threading
import time
import subprocess
import platform
import re
from datetime import datetime
from typing import Optional, Tuple, Dict
import re
from banner import (
    display_welcome_banner,
    display_project_info,
    display_security_info,
    display_startup_sequence
)

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeRemainingColumn
from rich.text import Text
from rich.align import Align
from rich import box

import pdf_report

BUFFER_SIZE = 4096
FILE_LISTEN_PORT = 9999
FILE_PEER_PORT = 9998
MESSAGE_LISTEN_PORT = 5500
MESSAGE_PEER_PORT = 5501

RECEIVED_DIRECTORY = "received_files_B"
MESSAGES_DIRECTORY = "messages_B"
os.makedirs(RECEIVED_DIRECTORY, exist_ok=True)
os.makedirs(MESSAGES_DIRECTORY, exist_ok=True)

HEADER_SIZE = 64
ENCODING_FORMAT = "utf-8"
ip_pattern = re.compile(
    r"^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
    r"\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
    r"\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
    r"\.(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$"
)

console = Console()
PEER_IP_ADDRESS = None

class ApplicationState:
    def __init__(self):
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public_key = self.private_key.public_key()
        self.peer_public_key = None
        self.message_connection = None
        self.connected = False
        self.auto_connect_attempted = False
        self.messages_sent = 0
        self.messages_received = 0
        self.files_sent = 0
        self.files_received = 0

state = ApplicationState()

def print_application_banner():
    banner_text = Text()
    banner_text.append("🔐 SECURE P2P CHAT & FILE TRANSFER\n", style="bold cyan")
    banner_text.append("RSA-2048 + AES-256 + SHA-256 Message Integrity\n", style="yellow")
    banner_text.append("User B", style="bold magenta")
    
    information_table = Table(show_header=False, box=box.ROUNDED, border_style="magenta")
    information_table.add_column(style="magenta", width=25)
    information_table.add_column(style="white")
    
    information_table.add_row("📥 Message Listen Port:", f"{MESSAGE_LISTEN_PORT}")
    information_table.add_row("📥 File Listen Port:", f"{FILE_LISTEN_PORT}")
    information_table.add_row("🎯 Peer IP:", f"{PEER_IP_ADDRESS}")
    information_table.add_row("📤 Peer Message Port:", f"{MESSAGE_PEER_PORT}")
    information_table.add_row("📤 Peer File Port:", f"{FILE_PEER_PORT}")
    
    console.print(Panel(Align.center(banner_text), border_style="magenta", padding=(1, 2)))
    console.print(information_table)
    console.print()

def log_message(message: str, level="INFO"):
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

def save_message_to_log(sender: str, content: str, message_type="text", verified=True):
    log_file = os.path.join(MESSAGES_DIRECTORY, "chat_history.txt")
    with open(log_file, "a", encoding="utf-8") as file:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        verify_status = "✓ VERIFIED" if verified else "✗ FAILED"
        file.write(f"[{timestamp}] {sender} ({message_type}) [{verify_status}]: {content}\n")

def compute_sha256_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def convert_to_human_readable_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024**2:
        return f"{size_bytes/1024:.2f} KB"
    elif size_bytes < 1024**3:
        return f"{size_bytes/(1024**2):.2f} MB"
    else:
        return f"{size_bytes/(1024**3):.2f} GB"

def ping_host(host: str, count: int = 4) -> Dict:
    system = platform.system().lower()
    
    try:
        if system == "windows":
            command = ["ping", "-n", str(count), host]
        else:
            command = ["ping", "-c", str(count), host]
        
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=count * 2 + 5
        )
        
        output = result.stdout + result.stderr
        statistics = parse_ping_output(output, system)
        statistics['host'] = host
        statistics['raw_output'] = output
        statistics['success'] = result.returncode == 0 and statistics['packets_received'] > 0
        
        return statistics
        
    except subprocess.TimeoutExpired:
        return {
            'host': host,
            'packets_sent': count,
            'packets_received': 0,
            'packet_loss': 100.0,
            'min_latency': 0,
            'max_latency': 0,
            'avg_latency': 0,
            'success': False,
            'raw_output': 'Timeout'
        }
    except Exception as error:
        return {
            'host': host,
            'packets_sent': count,
            'packets_received': 0,
            'packet_loss': 100.0,
            'min_latency': 0,
            'max_latency': 0,
            'avg_latency': 0,
            'success': False,
            'raw_output': f'Error: {str(error)}'
        }

def parse_ping_output(output: str, system: str) -> Dict:
    statistics = {
        'packets_sent': 0,
        'packets_received': 0,
        'packet_loss': 100.0,
        'min_latency': 0,
        'max_latency': 0,
        'avg_latency': 0
    }
    
    try:
        if system == "windows":
            sent_match = re.search(r'Sent = (\d+)', output)
            received_match = re.search(r'Received = (\d+)', output)
            
            if sent_match:
                statistics['packets_sent'] = int(sent_match.group(1))
            if received_match:
                statistics['packets_received'] = int(received_match.group(1))
            
            if statistics['packets_sent'] > 0:
                statistics['packet_loss'] = ((statistics['packets_sent'] - statistics['packets_received']) / statistics['packets_sent']) * 100
            
            latency_match = re.search(r'Minimum = (\d+)ms, Maximum = (\d+)ms, Average = (\d+)ms', output)
            if latency_match:
                statistics['min_latency'] = float(latency_match.group(1))
                statistics['max_latency'] = float(latency_match.group(2))
                statistics['avg_latency'] = float(latency_match.group(3))
        
        else:
            packet_match = re.search(r'(\d+) packets transmitted, (\d+).*received, ([\d.]+)% packet loss', output)
            if packet_match:
                statistics['packets_sent'] = int(packet_match.group(1))
                statistics['packets_received'] = int(packet_match.group(2))
                statistics['packet_loss'] = float(packet_match.group(3))
            
            latency_match = re.search(r'min/avg/max(?:/[\w]+)?\s*=\s*([\d.]+)/([\d.]+)/([\d.]+)', output)
            if latency_match:
                statistics['min_latency'] = float(latency_match.group(1))
                statistics['avg_latency'] = float(latency_match.group(2))
                statistics['max_latency'] = float(latency_match.group(3))
    
    except Exception as error:
        log_message(f"Warning: Could not parse ping output: {error}", "WARNING")
    
    return statistics

def display_ping_results(statistics: Dict):
    if not statistics['success']:
        quality = "❌ FAILED"
        quality_color = "red"
    elif statistics['avg_latency'] == 0:
        quality = "❓ UNKNOWN"
        quality_color = "yellow"
    elif statistics['avg_latency'] < 50:
        quality = "🟢 EXCELLENT"
        quality_color = "green"
    elif statistics['avg_latency'] < 150:
        quality = "🟡 GOOD"
        quality_color = "yellow"
    elif statistics['avg_latency'] < 300:
        quality = "🟠 FAIR"
        quality_color = "orange1"
    else:
        quality = "🔴 POOR"
        quality_color = "red"
    
    table = Table(title=f"📡 Ping Results - {statistics['host']}", box=box.ROUNDED, border_style="cyan")
    table.add_column("Metric", style="cyan", width=22)
    table.add_column("Value", style="white", width=25)
    
    table.add_row("Packets Sent", str(statistics['packets_sent']))
    table.add_row("Packets Received", str(statistics['packets_received']))
    table.add_row("Packet Loss", f"{statistics['packet_loss']:.1f}%")
    
    if statistics['success'] and statistics['avg_latency'] > 0:
        table.add_row("Min Latency", f"{statistics['min_latency']:.1f} ms")
        table.add_row("Avg Latency", f"{statistics['avg_latency']:.1f} ms")
        table.add_row("Max Latency", f"{statistics['max_latency']:.1f} ms")
        
        jitter = statistics['max_latency'] - statistics['min_latency']
        table.add_row("Jitter", f"{jitter:.1f} ms")
    
    table.add_row("Connection Quality", f"[{quality_color}]{quality}[/{quality_color}]")
    
    console.print(table)
    console.print()

def receive_all_bytes(socket_connection: socket.socket, number_of_bytes: int) -> Optional[bytes]:
    data = b""
    while len(data) < number_of_bytes:
        packet = socket_connection.recv(number_of_bytes - len(data))
        if not packet:
            return None
        data += packet
    return data

def send_public_key(socket_connection: socket.socket, public_key: rsa.RSAPublicKey):
    pem = public_key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
    header = str(len(pem)).ljust(HEADER_SIZE).encode(ENCODING_FORMAT)
    socket_connection.sendall(header + pem)

def receive_public_key(socket_connection: socket.socket) -> Optional[rsa.RSAPublicKey]:
    header = receive_all_bytes(socket_connection, HEADER_SIZE)
    if not header:
        return None
    length = int(header.decode(ENCODING_FORMAT).strip())
    pem = receive_all_bytes(socket_connection, length)
    if not pem:
        return None
    return serialization.load_pem_public_key(pem)

def encrypt_message(plaintext: str, peer_public_key: rsa.RSAPublicKey) -> Tuple[bytes, bytes, str]:
    message_hash = compute_sha256_hash(plaintext.encode(ENCODING_FORMAT))
    aes_key = Fernet.generate_key()
    cipher = Fernet(aes_key)
    encrypted_message = cipher.encrypt(plaintext.encode(ENCODING_FORMAT))
    
    encrypted_key = peer_public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )
    
    return encrypted_key, encrypted_message, message_hash

def decrypt_message(encrypted_key: bytes, encrypted_message: bytes, received_hash: str, private_key) -> Tuple[Optional[str], bool]:
    try:
        aes_key = private_key.decrypt(
            encrypted_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        cipher = Fernet(aes_key)
        plaintext = cipher.decrypt(encrypted_message).decode(ENCODING_FORMAT)
        
        computed_hash = compute_sha256_hash(plaintext.encode(ENCODING_FORMAT))
        integrity_verified = (computed_hash == received_hash)
        
        return plaintext, integrity_verified
        
    except Exception as error:
        log_message(f"Decryption error: {error}", "ERROR")
        return None, False

def send_file(file_path: str) -> Tuple[bool, str]:
    if not os.path.exists(file_path):
        return False, "File not found"
    
    try:
        start_time = time.time()
        
        with console.status("[yellow]Connecting to peer...[/yellow]", spinner="dots"):
            socket_connection = socket.create_connection((PEER_IP_ADDRESS, FILE_PEER_PORT), timeout=10)
        
        with open(file_path, "rb") as file:
            file_data = file.read()
        
        file_hash = compute_sha256_hash(file_data)
        file_name = os.path.basename(file_path)
        file_size = len(file_data)
        
        socket_connection.send(len(file_name.encode()).to_bytes(4, "big"))
        socket_connection.send(file_name.encode())
        socket_connection.send(file_size.to_bytes(8, "big"))
        socket_connection.send(file_hash.encode())
        
        sent = 0
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("•"),
            TextColumn("{task.completed}/{task.total} bytes"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"[yellow]Sending {file_name}...", total=file_size)
            
            while sent < file_size:
                chunk_size = min(BUFFER_SIZE, file_size - sent)
                chunk = file_data[sent:sent + chunk_size]
                socket_connection.sendall(chunk)
                sent += len(chunk)
                progress.update(task, advance=len(chunk))
        
        socket_connection.close()
        
        elapsed = time.time() - start_time
        speed = file_size / elapsed if elapsed > 0 else 0
        
        pdf_report.add_file(file_name, file_size, elapsed, speed, "sent")
        
        state.files_sent += 1
        
        log_message(f"File sent: {file_name} ({convert_to_human_readable_size(file_size)}) in {elapsed:.2f}s ({convert_to_human_readable_size(int(speed))}/s)", "FILE")
        save_message_to_log("User B", f"FILE: {file_name}", "file")
        
        return True, f"File sent successfully"
        
    except Exception as error:
        return False, f"File send error: {error}"

def receive_files_server():
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", FILE_LISTEN_PORT))
        server.listen(5)
        log_message(f"File server listening on port {FILE_LISTEN_PORT}", "INFO")
        
        while True:
            connection, address = server.accept()
            threading.Thread(target=handle_file_reception, args=(connection, address), daemon=True).start()
            
    except Exception as error:
        log_message(f"File server error: {error}", "ERROR")

def handle_file_reception(connection: socket.socket, address):
    try:
        start_time = time.time()
        
        name_length = int.from_bytes(connection.recv(4), "big")
        file_name = connection.recv(name_length).decode()
        file_size = int.from_bytes(connection.recv(8), "big")
        received_hash = connection.recv(64).decode()
        
        log_message(f"Receiving file: {file_name} ({convert_to_human_readable_size(file_size)})", "FILE")
        
        file_path = os.path.join(RECEIVED_DIRECTORY, file_name)
        received = 0
        file_data = b""
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("•"),
            TextColumn("{task.completed}/{task.total} bytes"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"[blue]Receiving {file_name}...", total=file_size)
            
            while received < file_size:
                bytes_to_receive = min(BUFFER_SIZE, file_size - received)
                chunk = connection.recv(bytes_to_receive)
                
                if not chunk:
                    break
                
                file_data += chunk
                received += len(chunk)
                progress.update(task, advance=len(chunk))
        
        elapsed = time.time() - start_time
        speed = file_size / elapsed if elapsed > 0 else 0
        
        computed_hash = compute_sha256_hash(file_data)
        
        if computed_hash == received_hash:
            with open(file_path, "wb") as file:
                file.write(file_data)
            
            pdf_report.add_file(file_name, file_size, elapsed, speed, "received")
            
            state.files_received += 1
            
            log_message(f"✅ File received & verified: {file_name} (SHA-256 ✓)", "SUCCESS")
            log_message(f"Saved to: {file_path}", "FILE")
            save_message_to_log("User A", f"FILE: {file_name}", "file", verified=True)
        else:
            log_message(f"File integrity check FAILED for {file_name}", "ERROR")
            save_message_to_log("User A", f"FILE: {file_name}", "file", verified=False)
        
    except Exception as error:
        log_message(f"File reception error: {error}", "ERROR")
    finally:
        connection.close()

def connect_to_peer(silent=False) -> bool:
    global PEER_IP_ADDRESS
    
    try:
        if not silent:
            with console.status(f"[cyan]Connecting to peer at {PEER_IP_ADDRESS}:{MESSAGE_PEER_PORT}...[/cyan]", spinner="dots"):
                socket_connection = socket.create_connection((PEER_IP_ADDRESS, MESSAGE_PEER_PORT), timeout=5)
        else:
            socket_connection = socket.create_connection((PEER_IP_ADDRESS, MESSAGE_PEER_PORT), timeout=5)
        
        send_public_key(socket_connection, state.public_key)
        peer_key = receive_public_key(socket_connection)
        
        if not peer_key:
            socket_connection.close()
            return False
        
        state.peer_public_key = peer_key
        state.message_connection = socket_connection
        state.connected = True
        state.auto_connect_attempted = True
        
        log_message("Connected! Key exchange complete 🔑", "SUCCESS")
        return True
        
    except Exception as error:
        if not silent:
            log_message(f"Connection failed: {error}", "ERROR")
            
            retry = Prompt.ask("[yellow]Would you like to enter a different IP address?[/yellow]", choices=["yes", "no"], default="no")
            
            if retry == "yes":
                new_ip = Prompt.ask("[cyan]Enter peer IP address[/cyan]")
                PEER_IP_ADDRESS = new_ip
                console.print(f"[green]Peer IP updated to: {PEER_IP_ADDRESS}[/green]\n")
                return connect_to_peer(silent=False)
        
        return False

def send_message(text: str, auto_connect=True) -> Tuple[bool, str]:
    if auto_connect and not state.connected and not state.auto_connect_attempted:
        log_message("Attempting to connect to peer...", "INFO")
        if not connect_to_peer(silent=True):
            return False, "Not connected to peer. Use $connect to establish connection."
    
    if not state.message_connection or not state.peer_public_key:
        return False, "Not connected to peer. Use $connect to establish connection."
    
    try:
        send_start = time.time()
        
        encrypted_key, encrypted_message, message_hash = encrypt_message(text, state.peer_public_key)
        
        header = str(len(encrypted_key)).ljust(HEADER_SIZE).encode(ENCODING_FORMAT)
        state.message_connection.sendall(header + encrypted_key)
        
        header = str(len(encrypted_message)).ljust(HEADER_SIZE).encode(ENCODING_FORMAT)
        state.message_connection.sendall(header + encrypted_message)
        
        header = str(len(message_hash)).ljust(HEADER_SIZE).encode(ENCODING_FORMAT)
        state.message_connection.sendall(header + message_hash.encode())
        
        send_latency = time.time() - send_start
        message_size = len(text.encode(ENCODING_FORMAT))
        
        pdf_report.add_message(message_size, send_latency, verified=True, direction="sent")
        
        state.messages_sent += 1
        
        timestamp = datetime.now().strftime('%H:%M')
        console.print(f"{'':>60}[magenta]{text}[/magenta] [dim]{timestamp}[/dim]")
        save_message_to_log("User B", text, "text", verified=True)
        
        return True, "Message sent"
        
    except Exception as error:
        state.message_connection = None
        state.connected = False
        state.auto_connect_attempted = False
        return False, f"Send error: {error}"

def handle_incoming_message(connection: socket.socket, address):
    try:
        peer_key = receive_public_key(connection)
        if not peer_key:
            return
        
        send_public_key(connection, state.public_key)
        
        state.peer_public_key = peer_key
        state.connected = True
        
        log_message("Incoming connection: Key exchange complete 🔑", "SUCCESS")
        
        while True:
            receive_start = time.time()
            
            header = receive_all_bytes(connection, HEADER_SIZE)
            if not header:
                break
            
            key_length = int(header.decode(ENCODING_FORMAT).strip())
            encrypted_key = receive_all_bytes(connection, key_length)
            if not encrypted_key:
                break
            
            header = receive_all_bytes(connection, HEADER_SIZE)
            if not header:
                break
            
            message_length = int(header.decode(ENCODING_FORMAT).strip())
            encrypted_message = receive_all_bytes(connection, message_length)
            if not encrypted_message:
                break
            
            header = receive_all_bytes(connection, HEADER_SIZE)
            if not header:
                break
            
            hash_length = int(header.decode(ENCODING_FORMAT).strip())
            received_hash = receive_all_bytes(connection, hash_length)
            if not received_hash:
                break
            
            received_hash = received_hash.decode()
            
            plaintext, verified = decrypt_message(encrypted_key, encrypted_message, received_hash, state.private_key)
            
            receive_latency = time.time() - receive_start
            
            if plaintext:
                message_size = len(plaintext.encode(ENCODING_FORMAT))
                
                pdf_report.add_message(message_size, receive_latency, verified=verified, direction="received")
                
                state.messages_received += 1
                
                timestamp = datetime.now().strftime('%H:%M')
                
                if verified:
                    console.print(f"[dim]{timestamp}[/dim] [blue]{plaintext}[/blue]")
                    save_message_to_log("User A", plaintext, "text", verified=True)
                else:
                    console.print(f"[dim]{timestamp}[/dim] [red]{plaintext}[/red]")
                    console.print(f"[bold red]⚠️  WARNING: Message integrity verification FAILED![/bold red]")
                    save_message_to_log("User A", plaintext, "text", verified=False)
            
    except Exception as error:
        log_message(f"Incoming message error: {error}", "ERROR")
    finally:
        connection.close()
        if state.message_connection == connection:
            state.connected = False

def message_server():
    try:
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", MESSAGE_LISTEN_PORT))
        server.listen(5)
        log_message(f"Message server listening on port {MESSAGE_LISTEN_PORT}", "INFO")
        
        while True:
            connection, address = server.accept()
            threading.Thread(target=handle_incoming_message, args=(connection, address), daemon=True).start()
            
    except Exception as error:
        log_message(f"Message server error: {error}", "ERROR")

def print_help():
    help_table = Table(title="📋 Available Commands", box=box.ROUNDED, border_style="magenta", show_header=True)
    help_table.add_column("Command", style="yellow", width=20)
    help_table.add_column("Description", style="white")
    
    help_table.add_row("<message>", "Send text message (auto-connects if needed)")
    help_table.add_row("$send <message>", "Send text message to peer")
    help_table.add_row("$file <path>", "Send file to peer")
    help_table.add_row("$connect", "Manually connect to peer")
    help_table.add_row("$ping [count]", "Test connection to peer (default: 4 packets)")
    help_table.add_row("$status", "Show connection status & statistics")
    help_table.add_row("$help", "Show this help message")
    help_table.add_row("$clear", "Clear screen")
    help_table.add_row("$quit", "Exit and generate PDF report")
    
    console.print(help_table)
    console.print("\n[cyan]💡 TIP:[/cyan] Messages appear WhatsApp-style - yours on right (magenta), theirs on left (blue)")
    console.print("[cyan]🔒 SECURITY:[/cyan] All messages verified with SHA-256. Warning shown only if verification fails!\n")

def show_status():
    status_table = Table(title="📊 Connection Status & Statistics", box=box.ROUNDED, border_style="magenta")
    status_table.add_column("Property", style="magenta", width=25)
    status_table.add_column("Value", style="white")
    
    status = "[green]🟢 Connected[/green]" if state.connected else "[red]🔴 Disconnected[/red]"
    key_exchanged = "[green]Yes ✓[/green]" if state.peer_public_key else "[red]No ✗[/red]"
    
    status_table.add_row("Connection Status", status)
    status_table.add_row("Peer IP Address", f"{PEER_IP_ADDRESS}")
    status_table.add_row("Peer Message Port", f"{MESSAGE_PEER_PORT}")
    status_table.add_row("Peer File Port", f"{FILE_PEER_PORT}")
    status_table.add_row("Public Key Exchanged", key_exchanged)
    status_table.add_row("Messages Sent", f"{state.messages_sent}")
    status_table.add_row("Messages Received", f"{state.messages_received}")
    status_table.add_row("Files Sent", f"{state.files_sent}")
    status_table.add_row("Files Received", f"{state.files_received}")
    
    console.print(status_table)
    console.print()

def command_line_interface():
    global PEER_IP_ADDRESS
    
    display_welcome_banner()
    display_project_info()
    display_security_info()
    display_startup_sequence(user_type="B")
    
   
    while True:
        PEER_IP_ADDRESS = Prompt.ask("Enter peer IP address", default="192.168.1.107")
        if ip_pattern.match(PEER_IP_ADDRESS):
            console.print(f"[green]Peer IP set to: {PEER_IP_ADDRESS}[/green]\n")
            break
        else:
            console.print("[red]Invalid IP address! Please enter a valid IPv4 address.[/red]")
    
    print_application_banner()
    
    with console.status("[cyan]Starting servers...[/cyan]", spinner="dots"):
        threading.Thread(target=message_server, daemon=True).start()
        threading.Thread(target=receive_files_server, daemon=True).start()
        time.sleep(0.5)
    
    console.print("[green]✅ Ready![/green] Type [yellow]$help[/yellow] for commands, or just start typing messages.\n")
    
    while True:
        try:
            user_input = Prompt.ask("[bold magenta]User-B[/bold magenta]").strip()
            
            if not user_input:
                continue
            
            if user_input.startswith("$"):
                parts = user_input.split(maxsplit=1)
                command = parts[0].lower()
                argument = parts[1] if len(parts) > 1 else ""
                
                if command == "$send":
                    if not argument:
                        console.print("[red]❌ Usage: $send <message>[/red]")
                    else:
                        success, message = send_message(argument)
                        if not success:
                            console.print(f"[red]❌ {message}[/red]")
                
                elif command == "$file":
                    if not argument:
                        console.print("[red]❌ Usage: $file <filepath>[/red]")
                    else:
                        clean_name = Path(argument).name
                        success, message = send_file(clean_name)
                        if not success:
                            console.print(f"[red]❌ {message}[/red]")
                
                elif command == "$ping":
                    count = 4
                    if argument:
                        try:
                            count = int(argument)
                            if count < 1 or count > 20:
                                console.print("[red]❌ Ping count must be between 1 and 20[/red]")
                                continue
                        except ValueError:
                            console.print("[red]❌ Invalid count. Usage: $ping [count][/red]")
                            continue
                    
                    console.print(f"[cyan]Running ping test to {PEER_IP_ADDRESS}...[/cyan]\n")
                    ping_results = ping_host(PEER_IP_ADDRESS, count)
                    display_ping_results(ping_results)
                    pdf_report.add_network_test('ping', ping_results)
                
                elif command == "$status":
                    show_status()
                
                elif command == "$help":
                    print_help()
                
                elif command == "$clear":
                    console.clear()
                    print_application_banner()
                
                elif command == "$connect":
                    connect_to_peer()
                
                elif command == "$quit" or command == "$exit":
                    console.print("\n[cyan]Generating performance report...[/cyan]")
                    try:
                        report = pdf_report.generate_report("B")
                        console.print(f"[green]✅ Report saved: {report}[/green]")
                    except Exception as error:
                        console.print(f"[yellow]⚠️ Report error: {error}[/yellow]")
                    console.print("[cyan]👋 Goodbye![/cyan]\n")
                    break
                
                else:
                    console.print(f"[red]❌ Unknown command: {command}[/red]. Type [yellow]$help[/yellow] for available commands.")
            
            else:
                success, message = send_message(user_input)
                if not success:
                    console.print(f"[red]❌ {message}[/red]")
        
        except KeyboardInterrupt:
            console.print("\n\n[cyan]Generating performance report...[/cyan]")
            try:
                report = pdf_report.generate_report("B")
                console.print(f"[green]✅ Report saved: {report}[/green]")
            except Exception as error:
                console.print(f"[yellow]⚠️ Report error: {error}[/yellow]")
            console.print("[cyan]👋 Goodbye![/cyan]\n")
            break
        except EOFError:
            console.print("\n\n[cyan]Generating performance report...[/cyan]")
            try:
                report = pdf_report.generate_report("B")
                console.print(f"[green]✅ Report saved: {report}[/green]")
            except Exception as error:
                console.print(f"[yellow]⚠️ Report error: {error}[/yellow]")
            console.print("[cyan]👋 Goodbye![/cyan]\n")
            break
        except Exception as error:
            console.print(f"[red]❌ Error: {error}[/red]")


if __name__ == "__main__":
    command_line_interface()