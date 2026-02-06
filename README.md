# ASTOC 전용 코인 지갑 백엔드 프로토타입

요청하신 요구사항(내부 송금 수수료 0원, 외부 출금 수수료, 가입 쿠폰 1개, 전화번호 인증 필수, 스태킹 1일 분배량 설정, 관리자 기능 잠금, Google 연동, 보안 중심)을 반영한 **로컬 실행용 파이썬 백엔드 프로토타입**입니다.

## 포함된 핵심 기능
- ASTOC 전용 지갑 생성
- 전화번호 OTP 인증 필수
- 사용자 간 내부 송금(수수료 없음)
- 외부 지갑 출금(기본 수수료 적용 + 가입 쿠폰 1회로 면제 가능)
- 스태킹 1일 분배량 사용자별 설정
- 관리자 계정(`noyunu120707@gmail.com`)에서 기능 잠금/해제 가능 (예: 출금 중단)
- Google 연동 계정 식별 필드
- 비밀번호 해시 저장, OTP 만료시간, 감사 로그(Audit Log)
- 추후 확장을 고려한 서비스/스토어 분리 구조

## 빠른 실행
```bash
python -m unittest discover -s tests -v
```

## 구조
- `astoc_wallet/models.py`: 도메인 모델
- `astoc_wallet/security.py`: 비밀번호 해시, OTP 생성/검증
- `astoc_wallet/store.py`: JSON 영속 스토어
- `astoc_wallet/service.py`: 비즈니스 로직
- `tests/test_wallet_service.py`: 요구사항 기반 테스트

## 참고
이 코드는 프로덕션 배포 전 단계의 기반 코드입니다. 실제 운영 시에는 아래가 추가되어야 합니다.
- 실 SMS/Google OAuth 연동
- DB 트랜잭션/락
- KMS/HSM 기반 키관리
- 접근제어, 이상거래 탐지(FDS), 상세 감사체계
- 컨테이너/CI/CD 보안 설정
