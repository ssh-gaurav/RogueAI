import io
import html
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

def generate_pdf_from_text(topic: str, text: str) -> io.BytesIO:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=72)
    styles = getSampleStyleSheet()
    
    title_style = styles['Title']
    normal_style = styles['Normal']
    
    story = []
    
    # Add title
    story.append(Paragraph(f"Research Report: {html.escape(topic)}", title_style))
    story.append(Spacer(1, 12))
    
    # Process text lines
    for line in text.split('\n'):
        line = line.strip()
        if not line:
            story.append(Spacer(1, 6))
        else:
            # Escape HTML characters to avoid reportlab parsing errors
            safe_line = html.escape(line)
            story.append(Paragraph(safe_line, normal_style))
            
    doc.build(story)
    buffer.seek(0)
    return buffer
