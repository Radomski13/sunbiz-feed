#!/usr/bin/env python3
"""Copy only the Pasco / Pinellas / Hillsborough records out of a Sunbiz daily
corporate file (yyyymmddc.txt), unchanged, one 1440-character record per line.

Usage: python3 tampabay_filter.py IN_FILE OUT_FILE
"""
import sys

REC_LEN = 1440
PASCO = set('33523 33524 33525 33526 33537 33539 33540 33541 33542 33543 33544 33545 33574 33576 34610 34637 '
            '34638 34639 34652 34653 34654 34655 34656 34667 34668 34669 34673 34674 34679 34680 34690 34691 '
            '34692'.split())
PINELLAS_EXTRA = set('34660 34677 34681 34682 34683 34684 34685 34688 34689 34695 34697 34698'.split())
HILLS = set('33503 33508 33509 33510 33511 33527 33530 33534 33547 33548 33549 33550 33556 33558 33559 33563 '
            '33564 33565 33566 33567 33568 33569 33570 33571 33572 33573 33575 33578 33579 33583 33584 33586 '
            '33587 33592 33594 33595 33596 33598'.split())


def local(z):
    z = z.strip()[:5]
    return z in PASCO or z in PINELLAS_EXTRA or z in HILLS or z.startswith(('336', '337'))


def records(raw):
    lines = [l for l in raw.splitlines() if l.strip()]
    if len(lines) <= 1 and len(raw) > REC_LEN * 2:  # no line breaks: fixed-length chunks
        lines = [raw[i:i + REC_LEN] for i in range(0, len(raw), REC_LEN)]
    return [l.ljust(REC_LEN) for l in lines]


def main(src, dst):
    raw = open(src, 'rb').read().decode('latin-1')
    keep = [r for r in records(raw) if local(r[334:344]) or local(r[460:470])]  # business or mailing ZIP
    with open(dst, 'w', encoding='latin-1', newline='\n') as f:
        for r in keep:
            f.write(r.rstrip('\r\n') + '\n')
    print(f'{src}: kept {len(keep)} Tampa Bay records')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
