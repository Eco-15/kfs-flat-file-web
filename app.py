import os
import tempfile
from pathlib import Path
from flask import Flask, request, render_template, send_file, after_this_request

from convert import convert

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB


@app.errorhandler(413)
def file_too_large(e):
    return render_template('index.html', error="File is too large. Maximum size is 16 MB."), 413


@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'GET':
        return render_template('index.html')

    uploaded = request.files.get('xlsm_file')
    if not uploaded or uploaded.filename == '':
        return render_template('index.html', error="No file selected.")

    if not uploaded.filename.lower().endswith('.xlsm'):
        return render_template('index.html', error="Only .xlsm files are accepted.")

    input_fd, input_path = tempfile.mkstemp(suffix='.xlsm')
    output_fd, output_path = tempfile.mkstemp(suffix='.txt')

    try:
        os.close(input_fd)
        os.close(output_fd)

        uploaded.save(input_path)
        convert(input_path, output_path)

        download_name = Path(uploaded.filename).stem + '.txt'

        @after_this_request
        def cleanup(response):
            try:
                os.remove(input_path)
                os.remove(output_path)
            except OSError:
                pass
            return response

        return send_file(
            output_path,
            as_attachment=True,
            download_name=download_name,
            mimetype='text/plain',
        )

    except AssertionError as e:
        _cleanup_pair(input_path, output_path)
        return render_template('index.html',
            error=f"Record length validation failed: {e}")

    except Exception as e:
        _cleanup_pair(input_path, output_path)
        msg = str(e)
        if 'Entry' in msg or 'sheet' in msg.lower() or 'worksheet' in msg.lower():
            return render_template('index.html',
                error="Could not read the file. Make sure the Excel template is unmodified and contains an 'Entry' sheet.")
        return render_template('index.html', error=f"Conversion failed: {msg}")


def _cleanup_pair(path_a, path_b):
    for p in (path_a, path_b):
        try:
            os.remove(p)
        except OSError:
            pass


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)
