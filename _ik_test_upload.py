import asyncio
from pathlib import Path
from app.images import get_imagekit
async def main():
    p = Path('ik_test.txt')
    p.write_text('hello', encoding='utf-8')
    ik = get_imagekit()
    with p.open('rb') as f:
        res = await ik.beta.v2.files.upload(
            file=f,
            file_name=p.name,
            use_unique_file_name=True,
            tags=['test'],
        )
    print('url=', getattr(res, 'url', None))
    print('name=', getattr(res, 'name', None))
asyncio.run(main())
