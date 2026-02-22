/**
 * ComfyUI Image Encryptor - Web扩展
 * 提供自定义UI支持
 */

import { app } from "../../scripts/app.js";

// 注册自定义节点样式
app.registerExtension({
    name: "ComfyUI.ImageEncryptor",
    async beforeRegisterNodeDef(nodeType, nodeData, app) {
        // 为文本显示节点添加自定义行为
        if (nodeData.name === "TextDisplayNode") {
            // 重写onExecuted方法来处理UI数据
            const onExecuted = nodeType.prototype.onExecuted;
            nodeType.prototype.onExecuted = function(message) {
                onExecuted?.apply(this, arguments);
                // 处理UI数据，在节点上显示文本
                if (message) {
                    const text = message.text || message;
                    this.showText(text);
                }
            };

            // 添加显示文本的方法
            nodeType.prototype.showText = function(text) {
                // 如果节点没有文本显示区域，创建一个
                if (!this.textWidget) {
                    // 创建一个DOM元素来显示文本
                    this.textWidget = document.createElement("div");
                    this.textWidget.style.cssText = `
                        background: #1a1a1a;
                        color: #ddd;
                        padding: 8px;
                        margin: 4px;
                        border-radius: 4px;
                        font-family: monospace;
                        font-size: 12px;
                        max-height: 200px;
                        overflow-y: auto;
                        white-space: pre-wrap;
                        word-break: break-all;
                        border: 1px solid #444;
                    `;
                    
                    // 添加到节点的DOM中
                    if (this.domElement) {
                        this.domElement.appendChild(this.textWidget);
                    }
                }
                
                // 更新文本内容
                this.textWidget.textContent = String(text);
                this.textWidget.title = String(text);
                
                // 存储当前文本
                this.currentText = String(text);
            };

            // 节点绘制时恢复文本显示
            const onDrawForeground = nodeType.prototype.onDrawForeground;
            nodeType.prototype.onDrawForeground = function(ctx) {
                onDrawForeground?.apply(this, arguments);
                
                // 如果有存储的文本，显示在节点上
                if (this.currentText && !this.textWidget) {
                    // 在节点画布上绘制文本
                    ctx.save();
                    ctx.fillStyle = "#ddd";
                    ctx.font = "12px monospace";
                    
                    const lines = this.currentText.split('\n');
                    const maxLines = 10;
                    const lineHeight = 14;
                    const startY = this.size[1] - 10 - Math.min(lines.length, maxLines) * lineHeight;
                    
                    for (let i = 0; i < Math.min(lines.length, maxLines); i++) {
                        let line = lines[i];
                        if (line.length > 30) {
                            line = line.substring(0, 27) + '...';
                        }
                        ctx.fillText(line, 10, startY + i * lineHeight);
                    }
                    
                    if (lines.length > maxLines) {
                        ctx.fillText(`... (${lines.length - maxLines} more lines)`, 10, startY + maxLines * lineHeight);
                    }
                    
                    ctx.restore();
                }
            };
        }
        
        if (nodeData.name === "PasswordGeneratorNode") {
            const onExecuted = nodeType.prototype.onExecuted;
            nodeType.prototype.onExecuted = function(message) {
                onExecuted?.apply(this, arguments);
                // 显示生成的密码
                if (message && message.password) {
                    if (this.widgets && this.widgets[0]) {
                        this.widgets[0].value = message.password;
                    }
                }
            };
        }
    },
    
    // 节点创建后的自定义设置
    async nodeCreated(node) {
        // 为加密节点添加颜色标识
        if (node.comfyClass === "EncryptImageNode") {
            node.color = "#3f789e";
            node.bgcolor = "#2a4a6a";
        }
        
        // 为解密节点添加颜色标识
        if (node.comfyClass === "DecryptImageNode") {
            node.color = "#4a9e3f";
            node.bgcolor = "#2a6a2a";
        }
        
        // 为密码生成节点添加颜色标识
        if (node.comfyClass === "PasswordGeneratorNode") {
            node.color = "#9e3f78";
            node.bgcolor = "#6a2a4a";
        }

        // 为文本显示节点添加初始化
        if (node.comfyClass === "TextDisplayNode") {
            node.size[1] = Math.max(node.size[1], 150); // 增加节点高度以显示文本
        }
    }
});
