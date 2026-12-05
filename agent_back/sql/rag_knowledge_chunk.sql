CREATE TABLE IF NOT EXISTS `rag_knowledge_chunk` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '主键',
  `knowledge_key` VARCHAR(100) NOT NULL COMMENT '知识点标识（条目级）',
  `category` VARCHAR(32) NOT NULL COMMENT '分类：积分规则/分类成色/碳减排/纠纷FAQ/商家服务',
  `title` VARCHAR(200) NOT NULL COMMENT '知识条目标题',
  `content` TEXT NOT NULL COMMENT '200-300字知识块正文',
  `chunk_no` INT NOT NULL DEFAULT 0 COMMENT '条目内块序号（短FAQ=0）',
  `keywords` TEXT NULL COMMENT '分词/关键词（keyword模式检索用）',
  `embedding` JSON NULL COMMENT '向量预留：keyword模式不写入，可空',
  `embedding_model` VARCHAR(64) NULL COMMENT '向量模型名（预留）',
  `embedding_dim` SMALLINT NULL COMMENT '向量维度（预留）',
  `content_hash` CHAR(64) NOT NULL COMMENT 'sha256(category+title+content)',
  `enabled` TINYINT NOT NULL DEFAULT 1 COMMENT '是否启用：0停用 1启用',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_knowledge_chunk` (`knowledge_key`, `chunk_no`),
  KEY `idx_category_enabled` (`category`, `enabled`, `id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='平台规则与FAQ知识块表'
