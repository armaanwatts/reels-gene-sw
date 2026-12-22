"""Run MLX in a separate environment so its dependencies never change the renderer."""
import base64, json, subprocess, sys, tempfile
from pathlib import Path

PYTHON = Path(__file__).resolve().parent/'.venv-voice/bin/python'
MODEL = 'mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16'

def synthesize(base, text, output):
    if not PYTHON.is_file():
        raise RuntimeError('Install the .venv-voice environment first.')
    subprocess.run([str(PYTHON),str(Path(__file__).resolve()),str(base/'my-voice.json'),str(output)],
                   input=text.encode(), check=True, timeout=1800)

if __name__ == '__main__':
    from mlx_audio.tts.utils import load_model
    import soundfile as sf
    import numpy as np
    profile=json.loads(Path(sys.argv[1]).read_text())
    text=sys.stdin.buffer.read().decode().strip()
    with tempfile.TemporaryDirectory() as folder:
        ref=Path(folder)/'ref.wav'
        ref.write_bytes(base64.b64decode(profile['audio']))
        model=load_model(MODEL)
        chunks=[]
        for result in model.generate(text=text, ref_audio=str(ref), ref_text=profile['transcript']):
            chunks.append(np.asarray(result.audio,dtype=np.float32).reshape(-1))
        if not chunks:
            raise RuntimeError('No speech generated.')
        sf.write(sys.argv[2],np.concatenate(chunks),result.sample_rate)
