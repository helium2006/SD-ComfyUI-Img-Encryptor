# ComfyUI Image Encryptor

ComfyUI图像加密解密插件，基于 `file_encryptor_gui_plus_pro.py` 的加密算法。
**不知道为什么，总是没办法在文本显示节点中显示文本，请先忽略文本显示节点与密码本查看节点，基础的加密解密功能均可实现**
## 功能特性

1. **张量转图片节点 (TensorToImageNode)** - 将ComfyUI张量转换为PIL Image对象
2. **图片转张量节点 (ImageToTensorNode)** - 将PIL Image对象转换回ComfyUI张量
3. **随机密码生成节点 (PasswordGeneratorNode)** - 生成强密码（可自定义长度，最少8位）
4. **加密节点 (EncryptImageNode)** - 加密图片并保存到ComfyUI output文件夹下的 `.enc` 文件夹
5. **解密节点 (DecryptImageNode)** - 解密加密文件，支持自动从密码本查找密码
6. **密码本保存节点 (PasswordBookNode)** - 手动保存文件名和密码到密码本
7. **文本显示节点 (TextDisplayNode)** - 接收字符串连接点输入并在节点上显示
8. **密码本查看节点 (PasswordBookViewerNode)** - 查看密码本中的所有条目

## 安装方法

### 方法1：下载源码解压后复制（推荐）
1. 将整个 `comfyui_image_encryptor` 文件夹复制到 ComfyUI 的 `custom_nodes` 目录下
2. 重启 ComfyUI

### 方法2：使用Git
```bash
cd ComfyUI/custom_nodes
git clone <repository_url> comfyui_image_encryptor
```

## 依赖项

确保已安装以下Python包：

```bash
pip install torch numpy pillow pycryptodome
```

可选依赖（用于更强的密钥派生）：
```bash
pip install argon2-cffi
```

## 使用说明

### 加密图片流程

1. 从VAE解码节点获取图片张量
2. 使用 **张量转图片节点** 将张量转换为PIL Image
3. 使用 **随机密码生成节点** 生成密码（或手动输入）
4. 使用 **加密节点** 加密图片
   - 输入：PIL Image、密码、图片格式（PNG/JPEG/WEBP）
   - 输出：原始图片、密码、加密文件名、操作信息
5. 加密文件将自动保存到ComfyUI output文件夹下的 `.enc` 文件夹
**如果需要将密码和对应文件保存至密码本，请使用密码本保存节点，正确连接password和encrypt_filename即可**

### 解密图片流程

1. 使用 **解密节点**
   - 文件选择：手动输入文件名
   - 密码：留空则自动从密码本查找，或手动输入
   - 输出：解密后的PIL Image、操作信息
2. 使用 **图片转张量节点** 将PIL Image转换为ComfyUI张量
3. 连接到图片预览或保存节点



### 密码本管理

- 密码本文件位于ComfyUI output文件夹下的 `.enc/password_book.json`
- 加密时密码会自动保存到密码本
- 解密时如未提供密码，会自动从密码本查找
- 使用 **密码本查看节点** 查看所有保存的条目

## 加密算法说明

本插件使用与 `file_encryptor` 项目相同的加密算法：

1. **密钥派生**：使用PBKDF2（100000轮）或Argon2id
2. **加密算法**：AES-256-CBC
3. **消息认证**：HMAC-SHA256
4. **数据格式**：salt(16) + iv(16) + ciphertext + mac(32)

## 节点列表

| 节点名称 | 功能 | 输入 | 输出 |
|---------|------|------|------|
| 张量转图片 | 张量转PIL | IMAGE | IMAGE_PIL, STRING |
| 图片转张量 | PIL转张量 | IMAGE_PIL | IMAGE, STRING |
| 随机密码生成 | 生成强密码 | INT(长度) | STRING(密码) |
| 加密图片 | 加密并保存 | IMAGE_PIL, STRING(密码), STRING(格式) | IMAGE_PIL, STRING(密码), STRING(文件名), STRING(信息) |
| 解密图片 | 解密文件 | COMBO(文件列表), STRING(密码,可选) | IMAGE_PIL, STRING(信息) |
| 密码本保存 | 保存密码记录 | STRING(文件名), STRING(密码) | STRING(信息) |
| 文本显示 | 显示文本（带连接点） | STRING(输入) | STRING(输出) |
| 密码本查看 | 查看密码本 | - | STRING(条目列表) |

## 注意事项

1. 加密文件夹 `.enc` 会被设置为隐藏文件夹
2. 密码本以明文JSON格式存储，请妥善保管
3. 建议定期备份密码本文件
4. 如忘记密码且密码本中无记录，将无法解密文件

## 许可证

MIT

