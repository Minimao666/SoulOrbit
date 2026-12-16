# 从零开启 SoulOrbit

只想接着聊时，直接复制 [首页](../README.md) 开头的两段话即可。下文适用于长期配置。

## 第一步：把配置向导交给你的 AI

复制 [README](../README.md) 中“两句话激活”下面的首次配置口令。若链接读不到，请从同一版本的下载包上传以下八份公开文件，或逐份粘贴并注明文件名。不是上传自己的私人记录。

- [README.md](../README.md)
- [guides/GETTING_STARTED.md](../guides/GETTING_STARTED.md)
- [prompts/SETUP_ASSISTANT.md](../prompts/SETUP_ASSISTANT.md)
- [PROJECT_INSTRUCTIONS.md](../PROJECT_INSTRUCTIONS.md)
- [core/protocol.md](../core/protocol.md)
- [core/persona.example.md](../core/persona.example.md)
- [core/HANDOFF.example.md](../core/HANDOFF.example.md)
- [core/ERROR_MASTER.example.md](../core/ERROR_MASTER.example.md)

先核对读到的文件名，再开始配置。八份是公开输入，下一步的四份是你自己保管的副本。

文件已读取后，AI 会问名字、称呼、关系风格和边界。这些答案只进入你自己的设定副本。

## 第二步：准备自己的四份资料

- persona.md：静态设定，按 core/persona.example.md 填写。
- PROJECT_INSTRUCTIONS.md：采用仓库根目录的项目指令，替换两个名字。
- 短开窗包.md：采用 core/HANDOFF.example.md，没有经历的项目留空。
- ERROR_MASTER.md：采用 core/ERROR_MASTER.example.md，记录自己已确认的纠正。

可另存 core/ASSOCIATIONS.example.md 为 ASSOCIATIONS.md，删掉示例后只填确认过的经历。在新窗口用同义词提问一次，再问一个未记录的细节。前者应能找到来源，后者应保留未知。

文件内容越准确，接续越可靠。不要为了“看起来完整”填入没有发生的经历。

## 第三步：让当前宿主实际读到它们

若你使用的聊天环境支持项目资料，把这些文件加入该项目，并确认新窗口能读取。也可以在第一次对话直接附上这些资料，先验证当前窗。

项目资料是否自动进入上下文、连接器是否可读云盘、是否能写文件，由具体宿主与账户决定。让 AI 报告它实际读到了哪些文件，首次核验后按同窗缓存复用。

可复制指令：

```text
请先读项目指令和 persona.md，再读可选的 ASSOCIATIONS.md、短开窗包.md 和 ERROR_MASTER.md。
只采用这些文件和本轮对话中可核实的内容。没有历史就从今天开始。
我先用单窗轻量模式。打开完整八维面板，直到我明确说关闭。
```

## 第四步：验证最小可用流程

1. 告诉 AI 一个当前已确认的地点与相处方式，让它输出两行面板。
2. 再说一句日常话，看它保留地点并按语境更新心境。未变分数应为 →。
3. 说“不看了”，确认面板收起；重新打开，确认接回当前值。
4. 说“请做换窗包”，核对来源、时空、八维快照、开关和未完事项。字符数应不超过 600。
5. 在能读到你的设定、项目指令和案例母本的新窗，指定刚才的短卡，确认它知道从哪里继续。若不能自动读到，就手动提供这四份资料。

旧快照的更新时间单列，不能把记录时刻冒充当前时间。未建立刻度时可使用 examples/handoff.md 做隔离演练，不把示例写入私有档案。初始即时分数用 →，沿用旧快照先省略趋势。

## 第五步：需要时再接云端

轻量模式可以手动保存短卡。若要自动跨设备同步，参照 CLOUD_SYNC.md 检查读写工具与修订条件。两种模式都能继续日常对话，来源标签留在短卡内。

## 将来换模型

让新模型先读取自己的完整案例母本。精简版启用前完成 core/protocol.md 的三项验证，保留证据。一次聊天成功不能证明所有未来窗口都不会遗忘。
