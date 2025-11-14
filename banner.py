#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CNNCEP Banner Module
ASCII Art welcome banner for the secure chat application
"""
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.align import Align

console = Console()

def display_welcome_banner():
    """Display the CNNCEP welcome banner with ASCII art."""
    
    banner = """
    ██████╗███╗   ██╗███╗   ██╗ ██████╗███████╗██████╗ 
   ██╔════╝████╗  ██║████╗  ██║██╔════╝██╔════╝██╔══██╗
   ██║     ██╔██╗ ██║██╔██╗ ██║██║     █████╗  ██████╔╝
   ██║     ██║╚██╗██║██║╚██╗██║██║     ██╔══╝  ██╔═══╝ 
   ╚██████╗██║ ╚████║██║ ╚████║╚██████╗███████╗██║     
    ╚═════╝╚═╝  ╚═══╝╚═╝  ╚═══╝ ╚═════╝╚══════╝╚═╝     
                                                        
    """
    
    # Create welcome text
    welcome_text = Text()
    welcome_text.append(banner, style="bold cyan")
    welcome_text.append("\n")
    welcome_text.append("    Computer Network Communication & Encryption Protocol\n", style="bold yellow")
    welcome_text.append("    Secure P2P Chat & File Transfer System\n", style="white")
    welcome_text.append("    Version 1.0.0 · CLI Edition\n\n", style="dim")
    
    welcome_text.append("    🔐 RSA-2048 Key Exchange\n", style="green")
    welcome_text.append("    🔒 AES-256 Encryption\n", style="green")
    welcome_text.append("    ✓  SHA-256 Integrity Verification\n", style="green")
    welcome_text.append("    🌐 P2P Network Architecture\n\n", style="green")
    
    welcome_text.append("    CNNCEP can securely transfer messages and files over LAN.\n", style="cyan")
    welcome_text.append("    Type /help for commands or just start typing messages.\n", style="cyan")
    welcome_text.append("    CNNCEP verifies integrity automatically - warnings shown only on failure.\n\n", style="dim")
    
    # Display in a panel
    console.print(Panel(
        Align.center(welcome_text),
        border_style="cyan",
        padding=(1, 2),
        title="[bold white]Welcome to CNNCEP[/bold white]",
        subtitle="[dim]Secure · Private · Fast[/dim]"
    ))
    console.print()

def display_simple_banner(user_type="A", peer_ip="", listen_ports=None):
    """Display a simpler banner for quick reference."""
    
    info_text = Text()
    info_text.append(f"╔════════════════════════════════════════════════╗\n", style="cyan")
    info_text.append(f"║  CNNCEP User-{user_type}  ", style="bold cyan")
    info_text.append(f"│ Secure P2P Chat System        ║\n", style="cyan")
    info_text.append(f"╠════════════════════════════════════════════════╣\n", style="cyan")
    
    if listen_ports:
        info_text.append(f"║  📥 Listening Ports: {listen_ports['msg']}/{listen_ports['file']}", style="white")
        info_text.append(f"                      ║\n", style="cyan")
    
    if peer_ip:
        info_text.append(f"║  🎯 Peer IP: {peer_ip}", style="white")
        info_text.append(f"                           ║\n", style="cyan")
    
    info_text.append(f"╚════════════════════════════════════════════════╝", style="cyan")
    
    console.print(info_text)
    console.print()

def display_project_info():
    """Display project information for academic purposes."""
    
    project_text = Text()
    project_text.append("\n")
    project_text.append("    📚 ACADEMIC PROJECT INFORMATION\n\n", style="bold yellow")
    project_text.append("    Course: Computer Communication Networks (CS-327)\n", style="white")
    project_text.append("    Project: Secure P2P Messaging with Encryption\n\n", style="white")
    
    project_text.append("    Team Members:\n", style="bold cyan")
    project_text.append("    • Arif Mehdi (CS-23057)\n", style="white")
    project_text.append("    • Sajjad Abidi (CS-23062)\n", style="white")
    project_text.append("    • Jibran Saleem (CS-23061)\n", style="white")
    project_text.append("    • Taha Naqvi (CS-23063)\n\n", style="white")
    
    project_text.append("    Implementation:\n", style="bold cyan")
    project_text.append("    ✓ TCP/IP Socket Programming\n", style="green")
    project_text.append("    ✓ Hybrid Cryptography (RSA + AES)\n", style="green")
    project_text.append("    ✓ Message Integrity Verification\n", style="green")
    project_text.append("    ✓ Real-time P2P Communication\n", style="green")
    project_text.append("    ✓ Secure File Transfer Protocol\n\n", style="green")
    
    console.print(Panel(
        Align.center(project_text),
        border_style="yellow",
        padding=(1, 2),
        title="[bold white]Project Details[/bold white]"
    ))
    console.print()

def display_security_info():
    """Display security features information."""
    
    security_text = Text()
    security_text.append("\n")
    security_text.append("    🔐 SECURITY FEATURES\n\n", style="bold red")
    
    security_text.append("    Encryption Layers:\n", style="bold cyan")
    security_text.append("    1. RSA-2048 ", style="yellow")
    security_text.append("→ Secure key exchange (asymmetric)\n", style="white")
    security_text.append("    2. AES-256 ", style="yellow")
    security_text.append("→ Message/file encryption (symmetric)\n", style="white")
    security_text.append("    3. SHA-256 ", style="yellow")
    security_text.append("→ Integrity verification (hashing)\n\n", style="white")
    
    security_text.append("    Protection Against:\n", style="bold cyan")
    security_text.append("    ✓ Eavesdropping (encryption)\n", style="green")
    security_text.append("    ✓ Man-in-the-middle (key exchange)\n", style="green")
    security_text.append("    ✓ Data tampering (integrity checks)\n", style="green")
    security_text.append("    ✓ Replay attacks (session keys)\n\n", style="green")
    
    security_text.append("    Network Protocol:\n", style="bold cyan")
    security_text.append("    • TCP/IP for reliable delivery\n", style="white")
    security_text.append("    • Separate channels for messages & files\n", style="white")
    security_text.append("    • Automatic error detection & recovery\n\n", style="white")
    
    console.print(Panel(
        Align.center(security_text),
        border_style="red",
        padding=(1, 2),
        title="[bold white]How CNNCEP Keeps You Secure[/bold white]"
    ))
    console.print()

def display_startup_sequence(user_type="A"):
    """Display animated startup sequence."""
    import time
    
    console.print(f"\n[bold cyan]Initializing CNNCEP User-{user_type}...[/bold cyan]\n")
    
    steps = [
        ("Generating RSA-2048 key pair", "✓", "green"),
        ("Initializing AES-256 cipher", "✓", "green"),
        ("Setting up SHA-256 hasher", "✓", "green"),
        ("Starting message server", "✓", "green"),
        ("Starting file transfer server", "✓", "green"),
        ("Configuring network sockets", "✓", "green"),
        ("Loading security protocols", "✓", "green"),
    ]
    
    for step, check, color in steps:
        console.print(f"  [{color}]{check}[/{color}] {step}")
        time.sleep(0.1)
    
    console.print(f"\n[bold green]✓ CNNCEP User-{user_type} ready![/bold green]\n")

# ASCII Art variants for different occasions
CNNCEP_SMALL = """
   ╔═══════════════════════════════╗
   ║  CNNCEP - Secure P2P Chat     ║
   ╚═══════════════════════════════╝
"""

CNNCEP_LARGE = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║   ██████╗███╗   ██╗███╗   ██╗ ██████╗███████╗██████╗    ║
    ║  ██╔════╝████╗  ██║████╗  ██║██╔════╝██╔════╝██╔══██╗   ║
    ║  ██║     ██╔██╗ ██║██╔██╗ ██║██║     █████╗  ██████╔╝   ║
    ║  ██║     ██║╚██╗██║██║╚██╗██║██║     ██╔══╝  ██╔═══╝    ║
    ║  ╚██████╗██║ ╚████║██║ ╚████║╚██████╗███████╗██║        ║
    ║   ╚═════╝╚═╝  ╚═══╝╚═╝  ╚═══╝ ╚═════╝╚══════╝╚═╝        ║
    ║                                                           ║
    ║      Computer Network Communication Encryption Protocol  ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
"""

def show_connection_banner():
    """Show banner when connection is established."""
    console.print("\n[bold green]╔════════════════════════════════════════╗[/bold green]")
    console.print("[bold green]║  🔗 Secure Connection Established    ║[/bold green]")
    console.print("[bold green]║  🔐 End-to-End Encryption Active     ║[/bold green]")
    console.print("[bold green]║  ✓  Ready for Secure Communication   ║[/bold green]")
    console.print("[bold green]╚════════════════════════════════════════╝[/bold green]\n")

if __name__ == "__main__":
    # Test the banner
    display_welcome_banner()
    display_project_info()
    display_security_info()
    display_startup_sequence("A")