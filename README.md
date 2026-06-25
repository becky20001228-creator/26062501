# 컨트롤러 재고 대시보드

Streamlit Community Cloud 배포용 앱입니다.

## 실행

```bash
streamlit run app.py
```

## 업로드 파일

- `.xlsx`
- `.xls`
- `.csv`

## 필수 컬럼

- `창고명`
- `품목`
- `규격`
- `양품 재고 수량`

컬럼명이 조금 달라도 비슷한 이름을 자동 인식합니다.

## Streamlit Community Cloud 배포

1. 이 저장소를 GitHub에 푸시합니다.
2. Streamlit Community Cloud에서 새 앱을 만듭니다.
3. Repository와 Branch를 선택합니다.
4. Main file path에 `app.py`를 지정합니다.
5. Deploy를 누릅니다.
