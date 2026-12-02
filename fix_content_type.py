# -*- coding: utf-8 -*-
"""
Corrige Content-Type de arquivos de vídeo no S3 via copy-in-place.
Não faz re-upload — apenas atualiza os metadados.
"""
import boto3, sys
sys.stdout.reconfigure(encoding='utf-8')

s3 = boto3.client('s3', region_name='us-east-1')
BUCKET = 'mediaflow-uploads-969430605054'

CONTENT_TYPES = {
    '.mp4':  'video/mp4',
    '.mkv':  'video/x-matroska',
    '.avi':  'video/x-msvideo',
    '.mov':  'video/quicktime',
    '.webm': 'video/webm',
    '.ts':   'video/mp2t',
}

paginator = s3.get_paginator('list_objects_v2')

fixed = 0
skipped = 0
errors = []

for page in paginator.paginate(Bucket=BUCKET, Prefix='users/'):
    for obj in page.get('Contents', []):
        key = obj['Key']
        ext = '.' + key.rsplit('.', 1)[-1].lower() if '.' in key else ''
        ct = CONTENT_TYPES.get(ext)
        if not ct:
            continue

        # Verificar Content-Type atual
        try:
            head = s3.head_object(Bucket=BUCKET, Key=key)
            current_ct = head.get('ContentType', '')
            if current_ct == ct:
                skipped += 1
                continue

            # Copy-in-place com novo Content-Type
            s3.copy_object(
                Bucket=BUCKET,
                CopySource={'Bucket': BUCKET, 'Key': key},
                Key=key,
                ContentType=ct,
                MetadataDirective='REPLACE',
                Metadata=head.get('Metadata', {})
            )
            fixed += 1
            print(f'FIXED: {key.split("/")[-1]} ({current_ct} -> {ct})')
        except Exception as e:
            errors.append(key)
            print(f'ERROR: {key.split("/")[-1]} - {e}')

print(f'\n{"="*50}')
print(f'Corrigidos: {fixed}')
print(f'Já corretos: {skipped}')
print(f'Erros: {len(errors)}')
