"""Build one offline HTML and one CSV for both teams of a SkillCorner match."""
import argparse
import os
from pathlib import Path
import sys


def main():
    """Parse source options before importing the configured report calculation.

    Args:
        None.

    Returns:
        None: Writes the requested HTML and a sibling CSV or reports a source error.
    """
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--match-id',type=int,required=True)
    parser.add_argument('--source',choices=['local','remote'])
    parser.add_argument('--data-root',type=Path)
    parser.add_argument('--output',type=Path,default=Path('data/processed/match_report.html'))
    args=parser.parse_args()
    if args.match_id<=0: parser.error('match-id must be positive')
    if args.data_root and args.source=='remote': parser.error('data-root requires local data')
    if args.source: os.environ['SKC_DATA_ROOT']=args.source
    if args.data_root:
        os.environ['SKC_DATA_ROOT']='local'
        os.environ['SKC_LOCAL_DATA_DIR']=str(args.data_root.resolve())
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
    from analytics_cup.report import build_match_report
    print(build_match_report(args.match_id,args.output).resolve())


if __name__=='__main__':
    main()
