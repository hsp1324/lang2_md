# v1.4.3 릴리스 노트

## Normal·Hard에서 LV10을 넘어 전직이 막히던 문제 수정

합류 전 전투에서 레벨이 오르면 정확히 LV10일 때만 열리는 클래스 체인지
화면을 건너뛰는 문제가 있었습니다. 같은 에뮬레이터에서도 NPC가 전투로 얻은
경험치에 따라 결과가 달라졌습니다.

Normal과 Hard에서 키스, 레스터, 제시카가 NPC로 전투해 경험치를 채워도
합류 전에는 1단계 LV10을 유지합니다. 합류 시 전직을 고른 뒤에는 원래
설정한 양의 경험치를 한 번 받습니다. 룬스톤 사용 시에는 합류 경험치를
다시 받지 않습니다. Original의 합류 방식과 게임 로직은 그대로입니다.

## 패처 선택

- 일본판 원본 ROM 또는 ZIP이 있다면 [릴리스 첨부 파일](https://github.com/hsp1324/lang2_md/releases/tag/v1.4.3)에서 운영체제에 맞는 패처 하나를 받으세요. Original·Normal·Hard 세 파일이 생성됩니다.
- 기존 한국어 v1.4.2 ROM은 [Normal 업데이트 ZIP](https://raw.githubusercontent.com/hsp1324/lang2_md/refs/tags/v1.4.3/dist/Langrisser-II-Normal-v1.4.2-to-v1.4.3.zip) 또는 [Hard 업데이트 ZIP](https://raw.githubusercontent.com/hsp1324/lang2_md/refs/tags/v1.4.3/dist/Langrisser-II-Hard-v1.4.2-to-v1.4.3.zip)으로도 갱신할 수 있습니다. [사용 방법과 RetroArch 검증 화면](https://github.com/hsp1324/lang2_md/blob/v1.4.3/docs/v1.4.3_validation.md)을 참고하세요.

## 이미 LV11 이상이 된 경우

1. 기존 ROM에서 게임 안의 저장을 하고 RetroArch를 완전히 종료합니다.
   사용 중인 ROM과 게임 내 저장 파일(`.srm`)을 복사해 보관합니다.
2. 같은 판의 v1.4.3으로 업데이트합니다. v1.4.2용 업데이트 ZIP은 ROM 이름을
   유지합니다. 새 이름의 ROM을 쓴다면 저장 폴더에서 `.srm` 복사본의
   기본 이름을 새 ROM에 맞춥니다.
3. 자동 상태 불러오기를 끄고 타이틀에서 버전 1.4.3을 확인한 뒤 게임 안의
   **불러오기**를 선택합니다. 예전 `.state` 파일은 사용하지 마세요.
4. 준비 화면에는 예전 레벨이 보일 수 있습니다. 전장에 출격하면 다음
   성장 판정에서 전직을 선택합니다. 아직 NPC라면 합류할 때까지 기다립니다.
   전직 후 다른 슬롯에 게임 내 저장을 해 두세요.

복구 대상은 키스의 호크나이트, 레스터의 크로코나이트, 제시카의 워록과
구버전 키스·레스터의 파이터입니다. 잘못 올라간 레벨과 MP·AT·DF·경험치는
합류 기준으로 되돌린 뒤 선택한 직업에 맞춰 다시 계산합니다. 이미 전직한
장수의 직업은 바꾸지 않습니다.
