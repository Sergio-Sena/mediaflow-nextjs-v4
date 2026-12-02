# -*- coding: utf-8 -*-
"""
Gera sprite sheet para hover preview de um vídeo no S3.
Extrai 10 frames distribuídos e monta em faixa 10x1 (320x180 cada frame).

Output: public/thumbnails/sprites/sergio_sena/Anime/Ebimaru/Scourge_of_the_Evil_decensored.jpg
S3 key: public/sprites/sergio_sena/Anime/Ebimaru/Scourge_of_the_Evil_decensored.jpg
"""
import boto3, subprocess, os, sys
sys.stdout.reconfigure(encoding='utf-8')

BUCKET   = 'mediaflow-uploads-969430605054'
S3_KEY   = 'users/sergio_sena/Anime/Ebimaru/Scourge_of_the_Evil_decensored.mp4'
FFMPEG   = r'C:\ffmpeg\bin\ffmpeg.exe'
FFPROBE  = r'C:\ffmpeg\bin\ffprobe.exe'
TEMP_DIR = os.path.join(os.environ['TEMP'], 'midiaflow_sprites')
FRAMES   = 10
FRAME_W  = 320
FRAME_H  = 180

os.makedirs(TEMP_DIR, exist_ok=True)

s3 = boto3.client('s3', region_name='us-east-1')

# 1. Obter duração via ffprobe + presigned URL
print('Gerando presigned URL...')
url = s3.generate_presigned_url('get_object', Params={'Bucket': BUCKET, 'Key': S3_KEY}, ExpiresIn=3600)

print('Obtendo duração do vídeo...')
r = subprocess.run(
    [FFPROBE, '-v', 'quiet', '-show_entries', 'format=duration',
     '-of', 'csv=p=0', url],
    capture_output=True, text=True, timeout=30
)
duration = float(r.stdout.strip())
print(f'Duração: {duration:.0f}s')

# 2. Extrair frames em intervalos distribuídos (evita início/fim)
frame_files = []
interval = duration / (FRAMES + 1)

for i in range(1, FRAMES + 1):
    ts = interval * i
    out = os.path.join(TEMP_DIR, f'frame_{i:02d}.jpg')
    subprocess.run(
        [FFMPEG, '-ss', str(ts), '-i', url,
         '-vframes', '1', '-q:v', '3',
         '-vf', f'scale={FRAME_W}:{FRAME_H}:force_original_aspect_ratio=decrease,pad={FRAME_W}:{FRAME_H}:(ow-iw)/2:(oh-ih)/2',
         '-y', out],
        capture_output=True, timeout=60
    )
    if os.path.exists(out) and os.path.getsize(out) > 0:
        frame_files.append(out)
        print(f'  Frame {i}/{FRAMES} @ {ts:.0f}s OK')
    else:
        print(f'  Frame {i}/{FRAMES} @ {ts:.0f}s FALHOU')

print(f'\n{len(frame_files)}/{FRAMES} frames extraídos')

# 3. Montar sprite horizontal com hstack
if len(frame_files) < FRAMES:
    print('ERRO: frames insuficientes para montar sprite')
    sys.exit(1)

sprite_path = os.path.join(TEMP_DIR, 'sprite.jpg')
inputs = []
for f in frame_files:
    inputs += ['-i', f]

filter_str = f'hstack=inputs={len(frame_files)}'
subprocess.run(
    [FFMPEG] + inputs + ['-filter_complex', filter_str, '-q:v', '3', '-y', sprite_path],
    capture_output=True, timeout=30
)

if not os.path.exists(sprite_path) or os.path.getsize(sprite_path) == 0:
    print('ERRO: falha ao montar sprite')
    sys.exit(1)

sprite_size = os.path.getsize(sprite_path) / 1024
print(f'Sprite gerado: {sprite_size:.0f} KB ({FRAME_W * FRAMES}x{FRAME_H}px)')

# 4. Upload para S3
parts = S3_KEY.split('/')  # users/sergio_sena/Anime/Ebimaru/video.mp4
sprite_key = 'public/sprites/' + '/'.join(parts[1:]).rsplit('.', 1)[0] + '.jpg'
print(f'\nUpload: {sprite_key}')
s3.upload_file(sprite_path, BUCKET, sprite_key, ExtraArgs={'ContentType': 'image/jpeg'})
print('Upload OK!')

# 5. Limpar temp
for f in frame_files:
    os.remove(f)
os.remove(sprite_path)

print(f'\nSprite disponível em:')
print(f's3://{BUCKET}/{sprite_key}')
print(f'\nDimensões do sprite: {FRAME_W * FRAMES}px x {FRAME_H}px')
print(f'Cada frame: {FRAME_W}px (background-position: -Npx 0 onde N = frame_index * {FRAME_W})')
