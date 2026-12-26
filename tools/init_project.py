"""Copy the maintained tools to a new project without replacing existing files."""
import argparse
import shutil
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('project', type=Path)
    args = p.parse_args()
    root = args.project.resolve()
    root.mkdir(parents=True, exist_ok=True)
    for name in ['tools', 'pdfs', 'pages', 'stage0', 'script', 'final', 'tts', 'work2', 'out', 'fonts', 'voices', 'models', 'rv']:
        (root/name).mkdir(exist_ok=True)
    for source in Path(__file__).parent.glob('*.py'):
        target = root/'tools'/source.name
        if target.exists():
            print('Kept existing:', target)
        else:
            shutil.copy2(source, target)
    tags = root/'script/name_tags.json'
    if not tags.exists(): tags.write_text('{}\n', encoding='utf-8')
    print(root)

if __name__ == '__main__':
    main()
