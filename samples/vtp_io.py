# -*- coding: utf-8 -*-
"""ParaView が書いたテキスト形式 VTP（三角形の面データ）を numpy で読む小さな関数"""
import re
import numpy as np


def _arr(txt, tag_regex):
    m = re.search(tag_regex + r'[^>]*>(.*?)</DataArray>', txt, re.S)
    return np.array(m.group(1).split(), dtype=float) if m else None


def read_vtp(path):
    txt = open(path, encoding='utf-8', errors='ignore').read()
    txt = re.sub(r'<Information.*?</Information>|<InformationKey.*?</InformationKey>', '', txt, flags=re.S)  # 付帯情報を除く
    pts_sec = re.search(r'<Points>(.*?)</Points>', txt, re.S).group(1)
    P = np.array(re.search(r'<DataArray[^>]*>(.*?)</DataArray>', pts_sec, re.S).group(1).split(), dtype=float).reshape(-1, 3)
    poly = re.search(r'<Polys>(.*?)</Polys>', txt, re.S).group(1)
    conn = _arr(poly, r'<DataArray[^>]*Name="connectivity"').astype(int)
    offs = _arr(poly, r'<DataArray[^>]*Name="offsets"').astype(int)
    cnt = np.diff(np.concatenate([[0], offs]))
    T = None
    cd = re.search(r'<CellData[^>]*>(.*?)</CellData>', txt, re.S)
    if cd:
        T = _arr(cd.group(1), r'<DataArray[^>]*Name="T"')
    return P, cnt, conn, T
