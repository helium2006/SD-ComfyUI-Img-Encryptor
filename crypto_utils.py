#!/usr/bin/env python3
"""
ComfyUI Image Encryptor - 加密核心工具模块
基于 file_encryptor_gui_plus_pro.py 的加密算法
"""

import os
import json
import hashlib
import hmac
import secrets
from pathlib import Path
from datetime import datetime, timezone

# 加密参数常量
SALT_LEN = 16
IV_LEN = 16
MAC_LEN = 32


def get_comfyui_output_dir() -> Path:
    """获取ComfyUI默认output文件夹路径"""
    # 尝试从环境变量获取
    output_dir = os.environ.get('COMFYUI_OUTPUT_DIR')
    if output_dir:
        return Path(output_dir)
    
    # 尝试从ComfyUI配置获取（向上查找ComfyUI目录）
    current = Path(__file__).resolve()
    for parent in current.parents:
        # 查找ComfyUI根目录（包含output文件夹）
        output_path = parent / 'output'
        if output_path.exists() and output_path.is_dir():
            return output_path
        # 检查是否是ComfyUI目录结构
        if (parent / 'comfy').exists() or (parent / 'server.py').exists():
            output_path = parent / 'output'
            return output_path
    
    # 默认使用当前工作目录下的output
    return Path('output')


def get_encrypted_folder() -> Path:
    """获取加密文件夹路径（ComfyUI output/.enc）"""
    output_dir = get_comfyui_output_dir()
    enc_folder = output_dir / '.enc'
    return enc_folder


# 加密文件夹路径（动态获取）
ENCRYPTED_FOLDER = get_encrypted_folder()
PASSWORD_BOOK_FILE = ENCRYPTED_FOLDER / 'password_book.json'


def ensure_encrypted_folder():
    """确保加密文件夹存在"""
    ENCRYPTED_FOLDER.mkdir(parents=True, exist_ok=True)
    # 在Windows上设置隐藏属性
    import sys
    if sys.platform == 'win32':
        try:
            import ctypes
            FILE_ATTRIBUTE_HIDDEN = 0x02
            ctypes.windll.kernel32.SetFileAttributesW(str(ENCRYPTED_FOLDER), FILE_ATTRIBUTE_HIDDEN)
        except Exception:
            pass


def random_bytes(n: int) -> bytes:
    """生成安全的随机字节"""
    return secrets.token_bytes(n)


def derive_key(password: bytes, salt: bytes) -> bytes:
    """
    使用PBKDF2派生密钥
    优先使用argon2，否则使用pbkdf2_hmac
    """
    try:
        from argon2.low_level import hash_secret_raw, Type
        return hash_secret_raw(
            secret=password,
            salt=salt,
            time_cost=4,
            memory_cost=64 * 1024,
            parallelism=2,
            hash_len=32,
            type=Type.ID
        )
    except ImportError:
        # 回退到PBKDF2
        return hashlib.pbkdf2_hmac('sha256', password, salt, 100000)


def encrypt_blob(blob: bytes, password: bytes) -> bytes:
    """
    加密字节数据
    格式: salt(16) + iv(16) + ciphertext + mac(32)
    """
    from Crypto.Cipher import AES
    from Crypto.Hash import SHA256
    from Crypto.Util.Padding import pad
    
    salt = random_bytes(SALT_LEN)
    iv = random_bytes(IV_LEN)
    
    # 派生加密密钥
    key = derive_key(password, salt)
    
    # AES-CBC加密
    cipher = AES.new(key, AES.MODE_CBC, iv)
    ct = cipher.encrypt(pad(blob, AES.block_size))
    
    # 计算HMAC
    mac = hmac.new(key, salt + iv + ct, SHA256).digest()
    
    return salt + iv + ct + mac


def decrypt_blob(blob: bytes, password: bytes) -> bytes:
    """
    解密字节数据
    """
    from Crypto.Cipher import AES
    from Crypto.Hash import SHA256
    from Crypto.Util.Padding import unpad
    
    if len(blob) < SALT_LEN + IV_LEN + MAC_LEN:
        raise ValueError('加密数据格式无效')
    
    salt = blob[:SALT_LEN]
    iv = blob[SALT_LEN:SALT_LEN + IV_LEN]
    ct = blob[SALT_LEN + IV_LEN:-MAC_LEN]
    mac = blob[-MAC_LEN:]
    
    # 派生密钥
    key = derive_key(password, salt)
    
    # 验证HMAC
    expected_mac = hmac.new(key, salt + iv + ct, SHA256).digest()
    if not hmac.compare_digest(mac, expected_mac):
        raise ValueError('密码错误或数据已被篡改')
    
    # 解密
    cipher = AES.new(key, AES.MODE_CBC, iv)
    return unpad(cipher.decrypt(ct), AES.block_size)


def generate_strong_password(length: int = 16) -> str:
    """
    生成强密码
    包含大小写字母、数字和特殊字符
    """
    import string
    
    if length < 8:
        length = 8
    
    # 确保每种类型的字符都包含
    password = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(string.punctuation)
    ]
    
    # 填充剩余长度
    all_chars = string.ascii_letters + string.digits + string.punctuation
    for _ in range(length - 4):
        password.append(secrets.choice(all_chars))
    
    # 打乱顺序
    secrets.SystemRandom().shuffle(password)
    
    return ''.join(password)


def save_password_to_book(filename: str, password: str):
    """
    保存文件名和密码到密码本
    """
    ensure_encrypted_folder()
    
    password_book = {}
    if PASSWORD_BOOK_FILE.exists():
        try:
            with open(PASSWORD_BOOK_FILE, 'r', encoding='utf-8') as f:
                password_book = json.load(f)
        except Exception:
            password_book = {}
    
    # 添加新记录
    password_book[filename] = {
        'password': password,
        'created_at': datetime.now(timezone.utc).isoformat()
    }
    
    # 保存密码本
    with open(PASSWORD_BOOK_FILE, 'w', encoding='utf-8') as f:
        json.dump(password_book, f, indent=2, ensure_ascii=False)


def find_password_in_book(filename: str) -> str:
    """
    在密码本中查找密码
    返回密码或空字符串（未找到）
    """
    if not PASSWORD_BOOK_FILE.exists():
        return ''
    
    try:
        with open(PASSWORD_BOOK_FILE, 'r', encoding='utf-8') as f:
            password_book = json.load(f)
        
        # 精确匹配
        if filename in password_book:
            return password_book[filename]['password']
        
        # 尝试匹配不带路径的文件名
        basename = Path(filename).name
        for key, value in password_book.items():
            if Path(key).name == basename:
                return value['password']
        
        return ''
    except Exception:
        return ''


def get_next_numbered_filename() -> str:
    """
    获取下一个数字编号的文件名
    扫描现有文件，找到最大的数字编号，返回下一个数字
    """
    ensure_encrypted_folder()
    
    max_num = 0
    try:
        for f in ENCRYPTED_FOLDER.glob('*.enc'):
            # 跳过密码本文件
            if f.name == 'password_book.json':
                continue
            # 尝试解析文件名中的数字
            try:
                num = int(f.stem)
                max_num = max(max_num, num)
            except ValueError:
                continue
    except Exception:
        pass
    
    return f'{max_num + 1}.enc'


def encrypt_image(image_bytes: bytes, password: str) -> tuple[bytes, str]:
    """
    加密图片字节数据
    返回: (加密后的数据, 生成的文件名)
    """
    ensure_encrypted_folder()
    
    # 加密数据
    encrypted_data = encrypt_blob(image_bytes, password.encode('utf-8'))
    
    # 生成数字编号文件名
    filename = get_next_numbered_filename()
    
    # 保存加密文件
    file_path = ENCRYPTED_FOLDER / filename
    with open(file_path, 'wb') as f:
        f.write(encrypted_data)
    
    # 保存密码到密码本
    save_password_to_book(filename, password)
    
    return encrypted_data, filename


def decrypt_image(filename: str, password: str = '') -> bytes:
    """
    解密图片文件
    如果未提供密码，会自动在密码本中查找
    支持数字编号文件名（不需要扩展名）
    """
    ensure_encrypted_folder()

    # 构建文件路径
    # 用户输入的文件名可能不带扩展名，自动添加 .enc
    if not filename.endswith('.enc'):
        filename += '.enc'

    file_path = ENCRYPTED_FOLDER / filename
    if not file_path.exists():
        # 尝试直接使用文件名
        file_path = ENCRYPTED_FOLDER / Path(filename).name
        if not file_path.exists():
            raise FileNotFoundError(f'找不到加密文件: {filename}')
    
    # 读取加密数据
    with open(file_path, 'rb') as f:
        encrypted_data = f.read()
    
    # 如果没有提供密码，从密码本查找
    if not password:
        password = find_password_in_book(filename)
        if not password:
            raise ValueError(f'未找到文件 {filename} 的密码，请手动输入密码')
    
    # 解密
    return decrypt_blob(encrypted_data, password.encode('utf-8'))


def get_password_book_entries() -> list[dict]:
    """
    获取密码本中的所有条目
    """
    if not PASSWORD_BOOK_FILE.exists():
        return []
    
    try:
        with open(PASSWORD_BOOK_FILE, 'r', encoding='utf-8') as f:
            password_book = json.load(f)
        
        entries = []
        for filename, info in password_book.items():
            entries.append({
                'filename': filename,
                'password': info['password'],
                'created_at': info.get('created_at', '')
            })
        return entries
    except Exception:
        return []


def get_encrypted_files() -> list[str]:
    """
    获取加密文件夹中所有以.enc为后缀的文件列表
    返回文件名列表（按修改时间倒序排列，最新的在前）
    """
    ensure_encrypted_folder()
    
    try:
        # 获取所有.enc文件
        enc_files = list(ENCRYPTED_FOLDER.glob('*.enc'))
        
        # 按修改时间排序（最新的在前）
        enc_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        
        # 只返回文件名
        return [f.name for f in enc_files]
    except Exception:
        return []
