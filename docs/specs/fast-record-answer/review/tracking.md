# Review Tracking

| Finding | Severity | Decision | Resolution | Verification | Regression |
|---|---|---|---|---|---|
| F-01 diagnostic latency ambiguity | Medium | accepted; resolved in design | 全18槽质量与单次生成/测量可用后，client首正文和generate区间各P50/P95比值≤1.0；线性插值/None，原正式≤+10%不变 | critic及defender均复读最终design.md | 首调用协议及临时观察器在实现阶段固定，未把未执行写成通过 |

F-02 High经critic/defender独立确认defended-with-alternative设计准入；永久回归已复现仅放行字段导致4条错误，并在版本约束后通过，待实施评审和提交，不标closed。三段式/独立并行设计已完成；QA36结束后逐字归档docs/specs/fast-record-answer再编码。没有实施、真实54/168或正式648资格预授，默认仍关闭。

| F-02 new firmware-field owner ambiguity | High | defended-with-alternative | 唯一显式anchor V版本与固件字段完整同版本才延续，否则清owner、不转peer | 版本守卫已实现，提交待定 | tests/unit/test_typed_comparison.py::test_record_field_ownership_and_version_identity；4 red→9 green，含coverage=None |
