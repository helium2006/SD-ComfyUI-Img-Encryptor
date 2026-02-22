#!/usr/bin/env python3
"""
ComfyUI Image Encryptor - 图像加密解密插件
基于 file_encryptor_gui_plus_pro.py 的加密算法

节点列表:
1. TensorToImageNode - 张量转图片
2. ImageToTensorNode - 图片转张量
3. PasswordGeneratorNode - 随机密码生成
4. EncryptImageNode - 加密节点
5. DecryptImageNode - 解密节点
6. PasswordBookNode - 密码本保存
7. TextDisplayNode - 文本显示
"""

import io
import torch
import numpy as np
from PIL import Image
from .crypto_utils import (
    encrypt_image,
    decrypt_image,
    generate_strong_password,
    save_password_to_book,
    find_password_in_book,
    get_password_book_entries,
    get_encrypted_files,
    ensure_encrypted_folder
)


class TensorToImageNode:
    """
    张量转图片节点
    接收VAE解码后的数据，将ComfyUI得出的张量转化为PIL库可以处理的图片数据
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
            },
        }
    
    RETURN_TYPES = ("IMAGE_PIL", "STRING")
    RETURN_NAMES = ("image_pil", "info")
    FUNCTION = "tensor_to_image"
    CATEGORY = "image_encryptor"
    
    def tensor_to_image(self, image):
        """
        将ComfyUI张量转换为PIL Image
        
        Args:
            image: ComfyUI图像张量，形状为 (batch, height, width, channels)
        
        Returns:
            image_pil: PIL Image对象列表
            info: 转换信息
        """
        # 确保输入是张量
        if not isinstance(image, torch.Tensor):
            return (None, "错误: 输入不是张量")
        
        # 处理批次维度
        if len(image.shape) == 4:
            # (batch, height, width, channels)
            images = []
            for i in range(image.shape[0]):
                img_tensor = image[i]
                # 转换为numpy数组
                img_np = img_tensor.cpu().numpy()
                # 从 (H, W, C) 转换为 (H, W, C)，值范围从 [0, 1] 到 [0, 255]
                img_np = (img_np * 255).clip(0, 255).astype(np.uint8)
                # 创建PIL Image
                pil_img = Image.fromarray(img_np)
                images.append(pil_img)
            
            info = f"成功转换 {len(images)} 张图片，尺寸: {images[0].size}, 模式: {images[0].mode}"
            return (images, info)
        
        elif len(image.shape) == 3:
            # (height, width, channels)
            img_np = image.cpu().numpy()
            img_np = (img_np * 255).clip(0, 255).astype(np.uint8)
            pil_img = Image.fromarray(img_np)
            info = f"成功转换图片，尺寸: {pil_img.size}, 模式: {pil_img.mode}"
            return ([pil_img], info)
        
        else:
            return (None, f"错误: 不支持的输入维度 {image.shape}")


class ImageToTensorNode:
    """
    图片转张量节点
    将PIL图片数据转化为ComfyUI认可的张量
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image_pil": ("IMAGE_PIL",),
            },
        }
    
    RETURN_TYPES = ("IMAGE", "STRING")
    RETURN_NAMES = ("image", "info")
    FUNCTION = "image_to_tensor"
    CATEGORY = "image_encryptor"
    
    def image_to_tensor(self, image_pil):
        """
        将PIL Image转换为ComfyUI张量
        
        Args:
            image_pil: PIL Image对象列表
        
        Returns:
            image: ComfyUI图像张量
            info: 转换信息
        """
        if image_pil is None or len(image_pil) == 0:
            return (None, "错误: 没有输入图片")
        
        tensors = []
        for pil_img in image_pil:
            # 确保图片是RGB模式
            if pil_img.mode != 'RGB':
                pil_img = pil_img.convert('RGB')
            
            # 转换为numpy数组
            img_np = np.array(pil_img).astype(np.float32) / 255.0
            
            # 转换为张量 (H, W, C)
            img_tensor = torch.from_numpy(img_np)
            tensors.append(img_tensor)
        
        # 合并批次
        if len(tensors) == 1:
            result = tensors[0].unsqueeze(0)  # (1, H, W, C)
        else:
            result = torch.stack(tensors, dim=0)  # (batch, H, W, C)
        
        info = f"成功转换 {len(tensors)} 张图片为张量，形状: {result.shape}"
        return (result, info)


class PasswordGeneratorNode:
    """
    随机密码生成节点
    生成位数自定义（不少于8位）的强密码
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "length": ("INT", {
                    "default": 16,
                    "min": 8,
                    "max": 64,
                    "step": 1,
                    "display": "number"
                }),
            },
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("password",)
    FUNCTION = "generate_password"
    CATEGORY = "image_encryptor"
    
    def generate_password(self, length):
        """
        生成强密码
        
        Args:
            length: 密码长度
        
        Returns:
            password: 生成的密码
        """
        password = generate_strong_password(length)
        return (password,)


class EncryptImageNode:
    """
    加密节点
    将图片数据加密并保存在output/.enc文件夹下
    同时输出加密时使用的密码和保存的加密文件的文件名
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image_pil": ("IMAGE_PIL",),
                "password": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "留空则自动生成密码"
                }),
                "format": (["PNG", "JPEG", "WEBP"], {"default": "PNG"}),
            },
        }
    
    RETURN_TYPES = ("IMAGE_PIL", "STRING", "STRING", "STRING")
    RETURN_NAMES = ("image_pil", "password", "filename", "info")
    FUNCTION = "encrypt_image"
    CATEGORY = "image_encryptor"
    
    def encrypt_image(self, image_pil, password, format):
        """
        加密图片
        
        Args:
            image_pil: PIL Image对象列表
            password: 加密密码，留空则自动生成
            format: 图片格式
        
        Returns:
            image_pil: 原始图片（透传）
            password: 使用的密码
            filename: 加密文件名
            info: 操作信息
        """
        if image_pil is None or len(image_pil) == 0:
            return (None, "", "", "错误: 没有输入图片")
        
        # 确保加密文件夹存在
        ensure_encrypted_folder()
        
        # 处理第一张图片（批次中的第一张）
        pil_img = image_pil[0]
        
        # 将图片转换为字节流
        img_buffer = io.BytesIO()
        if format == "JPEG":
            # JPEG不支持透明通道，转换为RGB
            if pil_img.mode in ('RGBA', 'P'):
                pil_img = pil_img.convert('RGB')
            pil_img.save(img_buffer, format='JPEG', quality=95)
        elif format == "WEBP":
            pil_img.save(img_buffer, format='WEBP', quality=95)
        else:
            # PNG
            pil_img.save(img_buffer, format='PNG')
        
        img_bytes = img_buffer.getvalue()
        
        # 如果没有提供密码，自动生成
        if not password:
            password = generate_strong_password(16)
        
        try:
            # 加密图片
            _, filename = encrypt_image(img_bytes, password)
            info = f"加密成功: {filename}，格式: {format}"
            return (image_pil, password, filename, info)
        except Exception as e:
            return (image_pil, password, "", f"加密失败: {str(e)}")


class DecryptImageNode:
    """
    解密节点
    读取output/.enc文件夹下的加密文件
    用户手动输入文件名（不需要扩展名）
    在未手动输入密码的条件下自动在密码本中搜索密码
    若没有则报错并解密为图片数据
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "filename": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "输入文件名（不需要扩展名，如: 1, 2, 3）"
                }),
            },
            "optional": {
                "password": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "留空则从密码本自动查找"
                }),
            }
        }
    
    RETURN_TYPES = ("IMAGE_PIL", "STRING")
    RETURN_NAMES = ("image_pil", "info")
    FUNCTION = "decrypt_image"
    CATEGORY = "image_encryptor"
    
    def decrypt_image(self, filename, password=""):
        """
        解密图片
        
        Args:
            filename: 加密文件名（从下拉列表选择）
            password: 密码，留空则从密码本查找
        
        Returns:
            image_pil: 解密后的PIL Image列表
            info: 操作信息
        """
        if not filename or filename == "(无加密文件)":
            return (None, "错误: 未选择有效的加密文件")
        
        try:
            # 解密图片
            decrypted_bytes = decrypt_image(filename, password)
            
            # 从字节流加载图片
            img_buffer = io.BytesIO(decrypted_bytes)
            pil_img = Image.open(img_buffer)
            
            # 转换为RGB模式（如果需要）
            if pil_img.mode != 'RGB':
                pil_img = pil_img.convert('RGB')
            
            info = f"解密成功: {filename}，尺寸: {pil_img.size}"
            return ([pil_img], info)
        
        except FileNotFoundError as e:
            return (None, f"错误: {str(e)}")
        except ValueError as e:
            return (None, f"错误: {str(e)}")
        except Exception as e:
            return (None, f"解密失败: {str(e)}")


class PasswordBookNode:
    """
    密码本保存节点
    在output/.enc文件夹中新建文本文档，追加文件名与对应的密码信息
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "filename": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "加密文件名"
                }),
                "password": ("STRING", {
                    "default": "",
                    "multiline": False,
                    "placeholder": "密码"
                }),
            },
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("info",)
    FUNCTION = "save_to_book"
    CATEGORY = "image_encryptor"
    
    def save_to_book(self, filename, password):
        """
        保存密码到密码本
        
        Args:
            filename: 文件名
            password: 密码
        
        Returns:
            info: 操作信息
        """
        if not filename or not password:
            return ("错误: 文件名和密码不能为空",)
        
        try:
            save_password_to_book(filename, password)
            return (f"成功保存到密码本: {filename}",)
        except Exception as e:
            return (f"保存失败: {str(e)}",)


class TextDisplayNode:
    """
    文本显示节点
    接受字符串连接点输入，在ComfyUI节点上显示文本信息，同时输出接收到的字符串
    注意：文本显示通过前端JavaScript实现，见web/image_encryptor.js
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {"forceInput": True}),  # 强制使用连接点输入
            },
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("text",)
    FUNCTION = "display_text"
    CATEGORY = "image_encryptor"
    OUTPUT_NODE = True  # 标记为输出节点，在ComfyUI中显示结果
    
    def display_text(self, text):
        """
        显示文本
        
        Args:
            text: 输入文本（从连接点接收）
        
        Returns:
            text: 透传文本
        """
        # 返回文本，前端JavaScript会在节点上显示
        return {"ui": {"text": text}, "result": (text,)}


class PasswordBookViewerNode:
    """
    密码本查看节点（额外功能）
    查看密码本中的所有条目
    """
    
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
        }
    
    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("entries",)
    FUNCTION = "view_book"
    CATEGORY = "image_encryptor"
    OUTPUT_NODE = True
    
    def view_book(self):
        """
        查看密码本内容
        
        Returns:
            entries: 密码本条目信息
        """
        entries = get_password_book_entries()
        
        if not entries:
            return ("密码本为空",)
        
        result = []
        result.append("=== 密码本内容 ===")
        for entry in entries:
            result.append(f"文件: {entry['filename']}")
            result.append(f"密码: {entry['password']}")
            result.append(f"创建时间: {entry['created_at']}")
            result.append("-" * 30)
        
        return ("\n".join(result),)


# 节点映射
NODE_CLASS_MAPPINGS = {
    "TensorToImageNode": TensorToImageNode,
    "ImageToTensorNode": ImageToTensorNode,
    "PasswordGeneratorNode": PasswordGeneratorNode,
    "EncryptImageNode": EncryptImageNode,
    "DecryptImageNode": DecryptImageNode,
    "PasswordBookNode": PasswordBookNode,
    "TextDisplayNode": TextDisplayNode,
    "PasswordBookViewerNode": PasswordBookViewerNode,
}

# 节点显示名称
NODE_DISPLAY_NAME_MAPPINGS = {
    "TensorToImageNode": "张量转图片 (Tensor To Image)",
    "ImageToTensorNode": "图片转张量 (Image To Tensor)",
    "PasswordGeneratorNode": "随机密码生成 (Password Generator)",
    "EncryptImageNode": "加密图片 (Encrypt Image)",
    "DecryptImageNode": "解密图片 (Decrypt Image)",
    "PasswordBookNode": "密码本保存 (Password Book Save)",
    "TextDisplayNode": "文本显示 (Text Display)",
    "PasswordBookViewerNode": "密码本查看 (Password Book Viewer)",
}

# Web扩展路径
WEB_DIRECTORY = "./web"

__all__ = [
    "NODE_CLASS_MAPPINGS",
    "NODE_DISPLAY_NAME_MAPPINGS",
    "WEB_DIRECTORY"
]
