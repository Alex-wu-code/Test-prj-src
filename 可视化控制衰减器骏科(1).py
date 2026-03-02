import tkinter as tk
from tkinter import ttk, messagebox
import asyncio
import telnetlib3
from asyncio import create_task
import threading
from functools import partial


class AttenuatorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("8通道衰减器控制")
        self.root.geometry("800x600")

        # 创建衰减器控制实例
        self.attenuator = AttenuatorControl()

        # 连接状态
        self.is_connected = False

        self.setup_gui()

        # 创建事件循环
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.run_async_loop, daemon=True)
        self.thread.start()

    def setup_gui(self):
        # 创建主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 连接设置区域
        connection_frame = ttk.LabelFrame(main_frame, text="连接设置", padding="5")
        connection_frame.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)

        ttk.Label(connection_frame, text="IP地址:").grid(row=0, column=0, padx=5)
        self.ip_var = tk.StringVar(value="192.168.1.100")
        self.ip_entry = ttk.Entry(connection_frame, textvariable=self.ip_var)
        self.ip_entry.grid(row=0, column=1, padx=5)

        ttk.Label(connection_frame, text="端口:").grid(row=0, column=2, padx=5)
        self.port_var = tk.StringVar(value="4001")
        self.port_entry = ttk.Entry(connection_frame, textvariable=self.port_var, width=10)
        self.port_entry.grid(row=0, column=3, padx=5)

        self.connect_button = ttk.Button(connection_frame, text="连接", command=self.toggle_connection)
        self.connect_button.grid(row=0, column=4, padx=5)

        # 状态显示
        self.status_var = tk.StringVar(value="未连接")
        status_label = ttk.Label(connection_frame, textvariable=self.status_var)
        status_label.grid(row=0, column=5, padx=5)

        # 创建通道控制区域
        channels_frame = ttk.LabelFrame(main_frame, text="通道控制", padding="5")
        channels_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)

        # 创建8个通道的控制界面
        self.channel_frames = []
        self.attenuation_vars = []

        for i in range(8):
            channel_frame = ttk.Frame(channels_frame)
            channel_frame.grid(row=i, column=0, sticky=(tk.W, tk.E), pady=2)

            ttk.Label(channel_frame, text=f"通道 {i + 1}:").grid(row=0, column=0, padx=5)

            # 衰减值输入
            atten_var = tk.StringVar(value="0.0")
            self.attenuation_vars.append(atten_var)
            atten_entry = ttk.Entry(channel_frame, textvariable=atten_var, width=10)
            atten_entry.grid(row=0, column=1, padx=5)
            ttk.Label(channel_frame, text="dB").grid(row=0, column=2)

            # 设置和读取按钮
            set_btn = ttk.Button(channel_frame, text="设置",
                                 command=partial(self.set_attenuation, i + 1))
            set_btn.grid(row=0, column=3, padx=5)

            read_btn = ttk.Button(channel_frame, text="读取",
                                  command=partial(self.read_attenuation, i + 1))
            read_btn.grid(row=0, column=4, padx=5)

            # 当前值显示
            current_var = tk.StringVar(value="-- dB")
            ttk.Label(channel_frame, textvariable=current_var).grid(row=0, column=5, padx=5)

            self.channel_frames.append({
                'frame': channel_frame,
                'current_value': current_var,
                'set_button': set_btn,
                'read_button': read_btn
            })

    def run_async_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def toggle_connection(self):
        if not self.is_connected:
            self.connect()
        else:
            self.disconnect()

    def connect(self):
        ip = self.ip_var.get()
        port = int(self.port_var.get())

        future = asyncio.run_coroutine_threadsafe(
            self.attenuator.dev_login(ip, port), self.loop)

        try:
            success = future.result(timeout=5)
            if success:
                self.is_connected = True
                self.status_var.set("已连接")
                self.connect_button.configure(text="断开")
                self.enable_channel_controls(True)
                messagebox.showinfo("连接状态", "成功连接到衰减器！")
            else:
                messagebox.showerror("连接错误", "无法连接到衰减器")
        except Exception as e:
            messagebox.showerror("连接错误", f"连接失败: {str(e)}")

    def disconnect(self):
        future = asyncio.run_coroutine_threadsafe(
            self.attenuator.dev_logout(), self.loop)

        try:
            success = future.result(timeout=5)
            if success:
                self.is_connected = False
                self.status_var.set("未连接")
                self.connect_button.configure(text="连接")
                self.enable_channel_controls(False)
                messagebox.showinfo("连接状态", "已断开连接")
        except Exception as e:
            messagebox.showerror("断开错误", f"断开连接失败: {str(e)}")

    def enable_channel_controls(self, enable=True):
        for channel in self.channel_frames:
            channel['set_button']['state'] = 'normal' if enable else 'disabled'
            channel['read_button']['state'] = 'normal' if enable else 'disabled'

    def set_attenuation(self, channel):
        if not self.is_connected:
            messagebox.showerror("错误", "请先连接设备")
            return

        try:
            value = float(self.attenuation_vars[channel - 1].get())
            if not 0 <= value <= 100:  # 假设衰减范围为0-100dB
                raise ValueError("衰减值必须在0-100dB之间")

            future = asyncio.run_coroutine_threadsafe(
                self.attenuator.dev_set(str(channel), str(value)), self.loop)
            success = future.result(timeout=5)

            if success:
                self.channel_frames[channel - 1]['current_value'].set(f"{value} dB")
            else:
                messagebox.showerror("设置错误", f"设置通道 {channel} 失败")
        except ValueError as e:
            messagebox.showerror("输入错误", str(e))
        except Exception as e:
            messagebox.showerror("错误", f"设置失败: {str(e)}")

    def read_attenuation(self, channel):
        if not self.is_connected:
            messagebox.showerror("错误", "请先连接设备")
            return

        try:
            future = asyncio.run_coroutine_threadsafe(
                self.attenuator.dev_get(str(channel)), self.loop)
            success, value = future.result(timeout=5)

            if success:
                self.channel_frames[channel - 1]['current_value'].set(f"{value} dB")
                self.attenuation_vars[channel - 1].set(str(value))
            else:
                messagebox.showerror("读取错误", f"读取通道 {channel} 失败")
        except Exception as e:
            messagebox.showerror("错误", f"读取失败: {str(e)}")

    def on_closing(self):
        if self.is_connected:
            if messagebox.askokcancel("退出", "是否确认退出程序？\n这将断开与设备的连接。"):
                self.disconnect()
                self.root.destroy()
        else:
            self.root.destroy()


# 衰减器控制类（从您的原始代码复制）
class AttenuatorControl:
    def __init__(self):
        self.reader = None
        self.writer = None

    async def dev_login(self, host_ip, port=4001):
        try:
            self.reader, self.writer = await telnetlib3.open_connection(host_ip, port)

            # 检查设备心跳
            HEART_BEAT_CMD = '*IDN?'
            HEART_BEAT_INFO = 'S/N 8-8-110'
            self.writer.write(HEART_BEAT_CMD + "\n")
            await self.writer.drain()

            await asyncio.sleep(1)
            ret = await self.reader.read(1024)

            if HEART_BEAT_INFO not in ret:
                print(f"{host_ip} 连接失败!")
                return False

            print(f"{host_ip} 连接成功!")
            return True

        except Exception as e:
            print(f"连接出错: {str(e)}")
            return False

    async def dev_logout(self):
        if self.writer:
            self.writer.close()
            await self.writer.wait_closed()
            self.writer = None
            self.reader = None
            print("已断开连接")
            return True
        return False

    async def dev_set(self, channel, value):
        if not self.writer:
            print("未连接到设备!")
            return False

        try:
            cmd = f'SA {channel} {value}'
            self.writer.write(cmd + "\n\r")
            await self.writer.drain()
            print(f"设置通道 {channel} 衰减值为 {value}dB")
            return True
        except Exception as e:
            print(f"设置失败: {str(e)}")
            return False

    async def dev_get(self, channel):
        if not self.writer:
            print("未连接到设备!")
            return False, None

        try:
            cmd = f'RA {channel}'
            self.writer.write(cmd + "\n\r")
            await self.writer.drain()

            await asyncio.sleep(0.5)
            result = await self.reader.read(1024)

            while '>>' not in result:
                chunk = await self.reader.read(1024)
                if not chunk:
                    break
                result += chunk

            result = result.strip()
            value = result.split(':')[1].strip()
            print(f"通道 {channel} 当前衰减值: {value}dB")
            return True, float(value)

        except Exception as e:
            print(f"读取失败: {str(e)}")
            return False, None


def main():
    root = tk.Tk()
    app = AttenuatorGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()