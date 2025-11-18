"""
Enhanced PDF Report Generator with Message Performance Metrics & Network Diagnostics
"""
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from datetime import datetime
import statistics

# Global metrics
files_sent = 0
files_received = 0
messages_sent = 0
messages_received = 0
file_data = []  # (name, size, time, speed, direction)
message_data = []  # (timestamp, size, latency, verified, direction)
network_tests = []  # Store network diagnostic results
session_start = datetime.now()

def add_file(name, size, time_sec, speed, direction="sent"):
    """Track file transfer with direction"""
    global files_sent, files_received
    file_data.append((name, size, time_sec, speed, direction))
    if direction == "sent":
        files_sent += 1
    else:
        files_received += 1

def add_message(size, latency, verified=True, direction="sent"):
    """Track message performance metrics"""
    global messages_sent, messages_received
    message_data.append((datetime.now(), size, latency, verified, direction))
    if direction == "sent":
        messages_sent += 1
    else:
        messages_received += 1

def add_network_test(test_type, results):
    """Track network diagnostic results (ping/traceroute)"""
    network_tests.append({
        'timestamp': datetime.now(),
        'type': test_type,
        'results': results
    })

def calculate_message_stats():
    """Calculate comprehensive message statistics"""
    if not message_data:
        return None
    
    latencies = [m[2] for m in message_data]
    sizes = [m[1] for m in message_data]
    verified_count = sum(1 for m in message_data if m[3])
    
    total_msgs = len(message_data)
    success_rate = (verified_count / total_msgs * 100) if total_msgs > 0 else 0
    avg_latency = statistics.mean(latencies) if latencies else 0
    min_latency = min(latencies) if latencies else 0
    max_latency = max(latencies) if latencies else 0
    avg_size = statistics.mean(sizes) if sizes else 0
    
    # Calculate throughput (bytes per second)
    if message_data:
        duration = (message_data[-1][0] - message_data[0][0]).total_seconds()
        total_bytes = sum(sizes)
        throughput = total_bytes / duration if duration > 0 else 0
    else:
        throughput = 0
    
    return {
        'total': total_msgs,
        'success_rate': success_rate,
        'avg_latency': avg_latency,
        'min_latency': min_latency,
        'max_latency': max_latency,
        'integrity_pass': verified_count,
        'avg_size': avg_size,
        'throughput': throughput
    }

def generate_report(user="B"):
    """Generate comprehensive PDF report"""
    filename = f"report_user_{user}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    doc = SimpleDocTemplate(filename, pagesize=letter, topMargin=0.5*inch, bottomMargin=0.5*inch)
    styles = getSampleStyleSheet()
    story = []
    
    # Custom styles
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=24,
        textColor=colors.HexColor('#2E86AB'),
        spaceAfter=30,
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        textColor=colors.HexColor('#A23B72'),
        spaceAfter=12,
    )
    
    # Title
    story.append(Paragraph(f"📊 Performance Report - User {user}", title_style))
    story.append(Paragraph(f"<i>Secure P2P Communication System</i>", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Session Info
    duration = (datetime.now() - session_start).total_seconds()
    session_info = f"""
    <b>Session Information</b><br/>
    Start Time: {session_start.strftime('%Y-%m-%d %H:%M:%S')}<br/>
    End Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}<br/>
    Duration: {int(duration // 60)}m {int(duration % 60)}s<br/>
    Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    """
    story.append(Paragraph(session_info, styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Overall Statistics
    story.append(Paragraph("📈 Overall Statistics", heading_style))
    overall_data = [
        ['Metric', 'Value'],
        ['Total Messages Sent', str(messages_sent)],
        ['Total Messages Received', str(messages_received)],
        ['Total Files Sent', str(files_sent)],
        ['Total Files Received', str(files_received)],
        ['Total Transfers', str(messages_sent + messages_received + files_sent + files_received)]
    ]
    
    overall_table = Table(overall_data, colWidths=[3*inch, 2*inch])
    overall_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2E86AB')),
        ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,0), 12),
        ('BOTTOMPADDING', (0,0), (-1,0), 12),
        ('BACKGROUND', (0,1), (-1,-1), colors.beige),
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.lightgrey])
    ]))
    story.append(overall_table)
    story.append(Spacer(1, 30))
    
    # Message Performance Analysis
    msg_stats = calculate_message_stats()
    if msg_stats:
        story.append(Paragraph("📨 Message Performance Analysis", heading_style))
        
        # Table 1: Message Statistics
        msg_stats_data = [
            ['Metric', 'Value'],
            ['Total Messages', str(msg_stats['total'])],
            ['Success Rate', f"{msg_stats['success_rate']:.2f}%"],
            ['Average Latency', f"{msg_stats['avg_latency']*1000:.2f} ms"],
            ['Minimum Latency', f"{msg_stats['min_latency']*1000:.2f} ms"],
            ['Maximum Latency', f"{msg_stats['max_latency']*1000:.2f} ms"],
            ['Integrity Pass', f"{msg_stats['integrity_pass']}/{msg_stats['total']}"]
        ]
        
        msg_table = Table(msg_stats_data, colWidths=[3*inch, 2*inch])
        msg_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#A23B72')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 12),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.beige),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.lightgrey])
        ]))
        story.append(msg_table)
        story.append(Spacer(1, 20))
        
        # Table 2: Message Throughput Analysis
        story.append(Paragraph("📊 Message Throughput Analysis", heading_style))
        throughput_data = [
            ['Metric', 'Value'],
            ['Average Message Size', f"{msg_stats['avg_size']:.2f} bytes"],
            ['Total Data Transferred', f"{sum(m[1] for m in message_data)/1024:.2f} KB"],
            ['Throughput', f"{msg_stats['throughput']/1024:.2f} KB/s"],
            ['Messages per Second', f"{msg_stats['total']/duration:.2f}" if duration > 0 else "0"]
        ]
        
        throughput_table = Table(throughput_data, colWidths=[3*inch, 2*inch])
        throughput_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#F18F01')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,0), 12),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.beige),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.lightgrey])
        ]))
        story.append(throughput_table)
        story.append(Spacer(1, 30))
    
    # File Transfer Details
    if file_data:
        story.append(Paragraph("📁 File Transfer Details", heading_style))
        fdata = [['Filename', 'Size', 'Time', 'Speed', 'Direction']]
        for name, size, time_sec, speed, direction in file_data:
            display_name = name[:25] + "..." if len(name) > 25 else name
            fdata.append([
                display_name,
                f"{size/1024:.2f} KB",
                f"{time_sec:.2f}s",
                f"{speed/1024:.2f} KB/s",
                direction.upper()
            ])
        
        file_table = Table(fdata, colWidths=[2*inch, 1*inch, 0.8*inch, 1*inch, 0.9*inch])
        file_table.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#06A77D')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('BOTTOMPADDING', (0,0), (-1,0), 12),
            ('BACKGROUND', (0,1), (-1,-1), colors.beige),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.lightgrey])
        ]))
        story.append(file_table)
        story.append(Spacer(1, 20))
        
        # File Transfer Summary
        total_sent = sum(size for _, size, _, _, d in file_data if d == "sent")
        total_received = sum(size for _, size, _, _, d in file_data if d == "received")
        avg_send_speed = statistics.mean([speed for _, _, _, speed, d in file_data if d == "sent"]) if files_sent > 0 else 0
        avg_recv_speed = statistics.mean([speed for _, _, _, speed, d in file_data if d == "received"]) if files_received > 0 else 0
        
        file_summary = f"""
        <b>File Transfer Summary:</b><br/>
        Total Data Sent: {total_sent/1024:.2f} KB<br/>
        Total Data Received: {total_received/1024:.2f} KB<br/>
        Average Send Speed: {avg_send_speed/1024:.2f} KB/s<br/>
        Average Receive Speed: {avg_recv_speed/1024:.2f} KB/s
        """
        story.append(Paragraph(file_summary, styles['Normal']))
    
    # Network Diagnostics Section
    if network_tests:
        story.append(Spacer(1, 30))
        story.append(Paragraph("🌐 Network Diagnostics", heading_style))
        
        # Get the latest or average ping results
        ping_tests = [test for test in network_tests if test['type'] == 'ping']
        
        if ping_tests:
            # Use the most recent ping test
            latest_ping = ping_tests[-1]['results']
            
            ping_data = [
                ['Metric', 'Value'],
                ['Target Host', latest_ping.get('host', 'N/A')],
                ['Packets Sent', str(latest_ping.get('packets_sent', 0))],
                ['Packets Received', str(latest_ping.get('packets_received', 0))],
                ['Packet Loss', f"{latest_ping.get('packet_loss', 0):.1f}%"],
                ['Min Latency', f"{latest_ping.get('min_latency', 0):.1f} ms"],
                ['Average Latency', f"{latest_ping.get('avg_latency', 0):.1f} ms"],
                ['Max Latency', f"{latest_ping.get('max_latency', 0):.1f} ms"],
                ['Connection Status', 'Success ✓' if latest_ping.get('success', False) else 'Failed ✗']
            ]
            
            ping_table = Table(ping_data, colWidths=[3*inch, 2*inch])
            ping_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#4ECDC4')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.whitesmoke),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,0), 12),
                ('BOTTOMPADDING', (0,0), (-1,0), 12),
                ('BACKGROUND', (0,1), (-1,-1), colors.beige),
                ('GRID', (0,0), (-1,-1), 1, colors.black),
                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.lightgrey])
            ]))
            story.append(ping_table)
            
            # Calculate quality assessment
            avg_latency = latest_ping.get('avg_latency', 0)
            if avg_latency < 50:
                quality = "Excellent 🟢"
            elif avg_latency < 150:
                quality = "Good 🟡"
            elif avg_latency < 300:
                quality = "Fair 🟠"
            else:
                quality = "Poor 🔴"
            
            story.append(Spacer(1, 10))
            quality_text = f"<b>Connection Quality Assessment:</b> {quality}"
            story.append(Paragraph(quality_text, styles['Normal']))
    
    # Footer
    story.append(Spacer(1, 40))
    footer_text = f"""
    <para align=center>
    <i>Generated by Secure P2P Communication System</i><br/>
    <i>RSA-2048 + AES-256 + SHA-256 Encryption</i>
    </para>
    """
    story.append(Paragraph(footer_text, styles['Normal']))
    
    doc.build(story)
    return filename