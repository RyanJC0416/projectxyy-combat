# projectxyy-combat

《逍遥游》ProjectXYY 策划侧战斗 SOP、规则铁律、Unity MCP 与导表/Perforce 交付工具包（Antigravity 插件，内置 GitHub 自动拉取）。

## 安装（Mac / Windows 通用）

```bash
git clone https://github.com/RyanJC0416/projectxyy-combat.git ~/.gemini/config/plugins/projectxyy-combat
```

Windows PowerShell：
```powershell
git clone https://github.com/RyanJC0416/projectxyy-combat.git "$env:USERPROFILE\.gemini\config\plugins\projectxyy-combat"
```

## 自动同步与手动更新

- **自动拉取**：内置 `hooks.json`（`SessionStart`），每次开新会话检查距上次同步是否超过 **30 分钟**；到点后在后台静默执行 `git pull --ff-only`，不阻塞启动、断网静默跳过。
- **保护本地改动**：如果插件目录有未提交的本地修改，自动拉取会跳过并提示，绝不强覆盖。
- **立即手动拉取**：
  ```bash
  node ~/.gemini/config/plugins/projectxyy-combat/scripts/sync_sop.mjs --force
  ```
- **迭代推送**：修改 `rules/AGENTS.md`、`skills/` 或 `scripts/` 后，在插件目录下正常 `git commit` + `git push` 即可分发给所有环境。
