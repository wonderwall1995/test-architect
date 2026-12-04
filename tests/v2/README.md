# v2 시험 (유지만)

v1 범위 밖 어댑터(지금은 Python api-blackbox)의 시험. 기본 회귀 시험(`python -m unittest discover -s tests`)은 이 폴더를 돌지 않는다(패키지가 아니라서 수집되지 않음). v2 어댑터를 손볼 때 직접 실행한다.

```
python -m unittest discover -s tests/v2
TA_ADAPTER_PYTHON=<pytest·httpx 설치 인터프리터> python -m unittest discover -s tests/v2
```
