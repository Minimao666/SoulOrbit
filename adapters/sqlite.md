# sqlite

用事务保存已消费消息、心意变化与待发布修订。冷档保存完整结案记录。备份使用 SQLite backup API，空目录恢复后执行 integrity_check。
