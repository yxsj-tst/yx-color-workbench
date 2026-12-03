# 交付备份格式草案 v0

状态：**accepted**（2026-12-03，随 P6 Gate；docs/118 默认）。配套 docs/116 §5。  
自研格式；不兼容、不解析第三方备份包。

## 1. 文件

| 项 | 值 |
|---|---|
| 扩展名 | `.yxcb`（YX Color Backup） |
| 容器 | ZIP（store 或 deflate）；根目录固定布局 |
| 主清单 | `manifest.json`（UTF-8） |
| 整包校验 | **必须**外置 `*.yxcb.sha256`（对 `.yxcb` 文件）；**并且**包内 `integrity/files.sha256` |

## 2. 根目录布局

```text
manifest.json
grade/
  <filter_instance_id>.json    # grade_state 快照
resources/
  <sha256>                     # 许可明确的 LUT/资源原文
  index.json                   # 资源清单：路径、用途、许可证、sha256、大小
integrity/
  files.sha256                 # 包内相对路径 → sha256
```

禁止包含：OBS 场景集合、密钥、cookie、绝对盘符路径、调试师主目录。

## 3. `manifest.json` 字段（v0）

```json
{
  "format": "yx-color-workbench.delivery-backup.v0",
  "format_version": 0,
  "product_version": "0.0.0-lab.0",
  "schema_versions": {
    "grade_state": 0,
    "binding": 0
  },
  "created_at_utc": "2026-12-03T00:00:00Z",
  "device_summary": {
    "hostname_hash": "<sha256-trunc>",
    "os": "Windows",
    "obs_version": "30.0.0"
  },
  "bindings": [
    {
      "filter_instance_id": "<uuid>",
      "source_uuid": "<uuid>",
      "obs_context_id": "<string>",
      "install_id": "<string>",
      "display_name": "主机位 · Capture HDMI"
    }
  ],
  "resources": [
    {
      "sha256": "<hex>",
      "role": "lut",
      "license": "customer-owned|bundled-permitted",
      "required": true
    }
  ],
  "compat": {
    "min_product_version": "0.0.0",
    "max_product_version": null,
    "migrations": []
  },
  "flags": {
    "includes_service_notes": false,
    "customer_safe": true
  }
}
```

`display_name` 仅显示；恢复匹配以 UUID / install / context 为准。

## 4. `grade/<id>.json`

- 内容为 P5 定义的 `grade_state` 版本化对象 + `revision`。  
- 不得内嵌未列入 `resources/` 的大文件。  
- 客户 UI **不渲染**其中的参数编辑器。

## 5. 校验规则（恢复前）

1. `format` / `format_version` 已知。  
2. 外置 `*.yxcb.sha256` 与 `.yxcb` 文件字节一致。  
3. `integrity/files.sha256` 与每个包内文件一致。  
4. 每个 `required` 资源存在且哈希匹配。  
5. 绑定身份与当前设备枚举可对齐；否则拒绝（首版无跨设备覆盖）。  
6. `schema_versions` 可迁移或精确匹配。  

任一步失败 → 不写滤镜状态；已建恢复点保留。

## 6. 负例（P6/P7 测试最少集）

| ID | 案例 | 期望 |
|---|---|---|
| B01 | 缺 required LUT | 拒绝 + 诊断码 |
| B02 | 篡改 grade JSON | 哈希失败拒绝 |
| B03 | 推流中恢复 | 阻止 |
| B04 | 源 UUID 不存在 | 拒绝 |
| B05 | 未来 schema 无迁移 | 拒绝 |
| B06 | 半写入后进程杀死 | 重开后为恢复点状态 |

## 7. 升级本格式

- `format_version` 递增；旧版读取器保留到支持矩阵宣布停止。  
- 破坏性变更走 P3/P6 迁移表，不静默改字段含义。  
