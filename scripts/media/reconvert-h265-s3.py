# -*- coding: utf-8 -*-
"""
Detecta arquivos H265/HEVC no S3, baixa, converte para H264 e re-envia.
Substitui o arquivo original no mesmo S3 key.

Uso:
  python reconvert-h265-s3.py --manual           # converte lista hardcoded
  python reconvert-h265-s3.py --manual --dry-run # mostra lista sem converter
  python reconvert-h265-s3.py --dry-run          # escaneia tudo, so lista
  python reconvert-h265-s3.py --prefix users/sergio_sena/Desenhos/
"""
import os
import sys
import subprocess
import boto3

sys.stdout.reconfigure(encoding='utf-8')

BUCKET   = 'mediaflow-uploads-969430605054'
PREFIX   = 'users/sergio_sena/'
FFMPEG   = r'C:\ffmpeg\bin\ffmpeg.exe'
FFPROBE  = r'C:\ffmpeg\bin\ffprobe.exe'
TEMP_DIR = os.path.join(os.environ['TEMP'], 'midiaflow_reconvert')

MANUAL_KEYS = [
    'users/sergio_sena/Desenhos/A_Era_do_Gelo_O_Big_Bang_2016_BluRay_DRONES_DUAL_BLUDV.mp4',
    'users/sergio_sena/Desenhos/Moana_Um_Mar_de_Aventuras_2016_BluRay_DD5_1_PriMaLHD_DUAL.mp4',
    'users/sergio_sena/Desenhos/The_Little_Mermaid_2_Return_to_the_Sea_2000_BluRay_DETAiLS.mp4',
]

s3 = boto3.client('s3', region_name='us-east-1')


def get_codec(filepath):
    cmd = [FFPROBE, '-v', 'quiet', '-select_streams', 'v:0',
           '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', filepath]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip().lower() if r.returncode == 0 else ''


def convert_h264(input_file, output_file):
    cmd = [FFMPEG, '-i', input_file,
           '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
           '-c:a', 'aac', '-b:a', '192k',
           '-movflags', '+faststart', '-y', output_file]
    r = subprocess.run(cmd, text=True)
    return r.returncode == 0


def generate_thumbnail(s3_key, local_video):
    parts = s3_key.split('/')
    thumb_key = 'public/thumbnails/' + '/'.join(parts[1:]).rsplit('.', 1)[0] + '.jpg'
    local_thumb = os.path.join(TEMP_DIR, 'thumb_' + parts[-1] + '.jpg')
    cmd = [FFMPEG, '-ss', '10', '-i', local_video, '-vframes', '1',
           '-q:v', '3', '-vf', 'scale=320:-1', '-y', local_thumb]
    subprocess.run(cmd, capture_output=True, timeout=60)
    if os.path.exists(local_thumb) and os.path.getsize(local_thumb) > 0:
        s3.upload_file(local_thumb, BUCKET, thumb_key, ExtraArgs={'ContentType': 'image/jpeg'})
        os.remove(local_thumb)
        return True
    return False


def run_conversion(to_convert):
    ok = 0
    errors = []
    for idx, (key, size) in enumerate(to_convert, 1):
        filename = key.split('/')[-1]
        print(f'\n[{idx}/{len(to_convert)}] {filename}')
        if size:
            print(f'  Tamanho: {size/1024/1024:.0f} MB')

        local_orig = os.path.join(TEMP_DIR, 'orig_' + filename)
        local_conv = os.path.join(TEMP_DIR, 'conv_' + filename)

        try:
            print('  Baixando...')
            s3.download_file(BUCKET, key, local_orig)

            print('  Convertendo H265 -> H264...')
            if not convert_h264(local_orig, local_conv):
                raise Exception('ffmpeg falhou')

            conv_size = os.path.getsize(local_conv)
            print(f'  Enviando... ({conv_size/1024/1024:.0f} MB)')
            s3.upload_file(local_conv, BUCKET, key,
                           ExtraArgs={'ContentType': 'video/mp4',
                                      'Metadata': {'codec': 'h264'}})

            print('  Gerando thumbnail...')
            generate_thumbnail(key, local_conv)

            print('  OK')
            ok += 1

        except Exception as e:
            print(f'  ERRO: {e}')
            errors.append((key, str(e)))
        finally:
            for f in [local_orig, local_conv]:
                if os.path.exists(f):
                    os.remove(f)

    print(f'\n{"="*60}')
    print(f'Convertidos: {ok}/{len(to_convert)}')
    if errors:
        print('Erros:')
        for k, e in errors:
            print(f'  {k}: {e}')


def main():
    dry_run = '--dry-run' in sys.argv
    manual  = '--manual' in sys.argv
    prefix  = PREFIX
    for i, arg in enumerate(sys.argv):
        if arg == '--prefix' and i + 1 < len(sys.argv):
            prefix = sys.argv[i + 1]

    os.makedirs(TEMP_DIR, exist_ok=True)

    if manual:
        print(f'Modo manual - {len(MANUAL_KEYS)} arquivos\n')
        for k in MANUAL_KEYS:
            print(f'  {k}')
        if dry_run:
            return
        print()
        run_conversion([(k, 0) for k in MANUAL_KEYS])
        return

    # Scan completo
    print(f'Escaneando s3://{BUCKET}/{prefix}')
    if dry_run:
        print('DRY-RUN - nenhum arquivo sera alterado\n')

    paginator = s3.get_paginator('list_objects_v2')
    candidates = []
    for page in paginator.paginate(Bucket=BUCKET, Prefix=prefix):
        for obj in page.get('Contents', []):
            key = obj['Key']
            if key.lower().endswith('.mp4'):
                candidates.append((key, obj['Size']))

    print(f'Total mp4: {len(candidates)}\n')

    to_convert = []
    for key, size in candidates:
        url = s3.generate_presigned_url('get_object', Params={'Bucket': BUCKET, 'Key': key}, ExpiresIn=300)
        codec = get_codec(url)
        if codec in ('hevc', 'h265'):
            print(f'  H265: {key} ({size/1024/1024:.0f} MB)')
            to_convert.append((key, size))
        else:
            print(f'  OK  : {key} ({codec})')

    print(f'\nH265 encontrados: {len(to_convert)}')
    if not to_convert or dry_run:
        return

    run_conversion(to_convert)


if __name__ == '__main__':
    main()
