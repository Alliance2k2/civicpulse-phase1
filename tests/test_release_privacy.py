from reportlab.pdfgen import canvas

from civicpulse.privacy import scan_release_text


def test_privacy_detects_embedded_values_in_logs_html_and_pdf(workspace):
    sentinel='SYNTHETIC PRIVATE PERSON'
    log=workspace.root/'application.log'
    log.write_text('User record: '+sentinel,encoding='utf-8')
    html=workspace.root/'download.html'
    html.write_text('<p>Safe title</p><script>const row="'+sentinel+'";</script>',encoding='utf-8')
    pdf=workspace.root/'report.pdf'
    document=canvas.Canvas(str(pdf))
    document.drawString(40,700,sentinel)
    document.save()
    result=scan_release_text([log,html,pdf],{sentinel.casefold()})
    assert set(result['known_value_hit_files'])=={str(log),str(html),str(pdf)}
    assert not result['unverified_media']


def test_unreadable_media_is_not_falsely_certified(workspace):
    image=workspace.root/'screenshot.png'
    image.write_bytes(b'synthetic image placeholder')
    result=scan_release_text([image],{'synthetic private person'})
    assert len(result['unverified_media'])==1
