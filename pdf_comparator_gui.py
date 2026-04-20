#!/usr/bin/env python3
"""
PDF文件比较工具 - 图形化界面
支持文本比较和视觉比较两种方式
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path
import threading
import os
import sys
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

from pdf_comparator import TextComparator, VisualComparator, DiffGenerator
from pdf_comparator.text_comparator import PageTextDiff, TextDiff
from pdf_comparator.visual_comparator import VisualDiff


class PDFComparatorGUI:
    """PDF比较工具图形化界面"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("PDF 文件比较工具")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)
        
        self.pdf1_path = tk.StringVar()
        self.pdf2_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.compare_type = tk.StringVar(value="text")
        self.output_type = tk.StringVar(value="gui")
        
        self.text_diffs = []
        self.text_stats = {}
        self.visual_diffs = []
        self.visual_stats = {}
        self.visual_comparator = None
        
        self._setup_ui()
    
    def _setup_ui(self):
        """设置用户界面"""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        file_frame = ttk.LabelFrame(main_frame, text="文件选择", padding="10")
        file_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(file_frame, text="PDF 文件 1:").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(file_frame, textvariable=self.pdf1_path, width=60).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(file_frame, text="浏览...", command=lambda: self._browse_file(self.pdf1_path)).grid(row=0, column=2, padx=5, pady=5)
        
        ttk.Label(file_frame, text="PDF 文件 2:").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Entry(file_frame, textvariable=self.pdf2_path, width=60).grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(file_frame, text="浏览...", command=lambda: self._browse_file(self.pdf2_path)).grid(row=1, column=2, padx=5, pady=5)
        
        options_frame = ttk.LabelFrame(main_frame, text="比较选项", padding="10")
        options_frame.pack(fill=tk.X, pady=(0, 10))
        
        compare_type_frame = ttk.Frame(options_frame)
        compare_type_frame.pack(fill=tk.X, pady=5)
        ttk.Label(compare_type_frame, text="比较类型:").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(compare_type_frame, text="仅文本", variable=self.compare_type, value="text").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(compare_type_frame, text="仅视觉", variable=self.compare_type, value="visual").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(compare_type_frame, text="文本+视觉", variable=self.compare_type, value="both").pack(side=tk.LEFT, padx=10)
        
        output_type_frame = ttk.Frame(options_frame)
        output_type_frame.pack(fill=tk.X, pady=5)
        ttk.Label(output_type_frame, text="输出方式:").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(output_type_frame, text="在此界面查看", variable=self.output_type, value="gui").pack(side=tk.LEFT, padx=10)
        ttk.Radiobutton(output_type_frame, text="导出到PDF文件", variable=self.output_type, value="pdf").pack(side=tk.LEFT, padx=10)
        
        output_frame = ttk.Frame(options_frame)
        output_frame.pack(fill=tk.X, pady=5)
        ttk.Label(output_frame, text="输出文件:").pack(side=tk.LEFT, padx=5)
        ttk.Entry(output_frame, textvariable=self.output_path, width=60).pack(side=tk.LEFT, padx=5)
        ttk.Button(output_frame, text="另存为...", command=self._browse_save_file).pack(side=tk.LEFT, padx=5)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.compare_button = ttk.Button(button_frame, text="开始比较", command=self._start_compare)
        self.compare_button.pack(side=tk.LEFT, padx=5)
        
        self.clear_button = ttk.Button(button_frame, text="清除结果", command=self._clear_results)
        self.clear_button.pack(side=tk.LEFT, padx=5)
        
        self.export_button = ttk.Button(button_frame, text="导出报告", command=self._export_report, state=tk.DISABLED)
        self.export_button.pack(side=tk.LEFT, padx=5)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(button_frame, variable=self.progress_var, maximum=100, length=200)
        self.progress_bar.pack(side=tk.RIGHT, padx=10)
        
        self.status_label = ttk.Label(button_frame, text="就绪")
        self.status_label.pack(side=tk.RIGHT, padx=10)
        
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        summary_frame = ttk.Frame(notebook, padding="10")
        notebook.add(summary_frame, text="比较摘要")
        
        self.summary_text = scrolledtext.ScrolledText(summary_frame, wrap=tk.WORD, width=80, height=20)
        self.summary_text.pack(fill=tk.BOTH, expand=True)
        
        text_diff_frame = ttk.Frame(notebook, padding="10")
        notebook.add(text_diff_frame, text="文本差异")
        
        self.text_diff_text = scrolledtext.ScrolledText(text_diff_frame, wrap=tk.WORD, width=80, height=20)
        self.text_diff_text.pack(fill=tk.BOTH, expand=True)
        
        self.text_diff_text.tag_configure("addition", background="#e8f5e9", foreground="#2e7d32")
        self.text_diff_text.tag_configure("deletion", background="#ffebee", foreground="#c62828")
        self.text_diff_text.tag_configure("header", font=("Arial", 12, "bold"), foreground="#1a5276")
        self.text_diff_text.tag_configure("normal", foreground="#666666")
        
        visual_diff_frame = ttk.Frame(notebook, padding="10")
        notebook.add(visual_diff_frame, text="视觉差异")
        
        self.visual_canvas = tk.Canvas(visual_diff_frame, bg="white")
        self.visual_scrollbar_y = ttk.Scrollbar(visual_diff_frame, orient=tk.VERTICAL, command=self.visual_canvas.yview)
        self.visual_scrollbar_x = ttk.Scrollbar(visual_diff_frame, orient=tk.HORIZONTAL, command=self.visual_canvas.xview)
        
        self.visual_canvas.configure(yscrollcommand=self.visual_scrollbar_y.set, xscrollcommand=self.visual_scrollbar_x.set)
        
        self.visual_scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.visual_scrollbar_x.pack(side=tk.BOTTOM, fill=tk.X)
        self.visual_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.visual_inner_frame = ttk.Frame(self.visual_canvas)
        self.visual_canvas.create_window((0, 0), window=self.visual_inner_frame, anchor=tk.NW)
        self.visual_inner_frame.bind("<Configure>", self._on_visual_frame_configure)
        
        self.visual_image_labels = []
        self.visual_images = []
        
        self._setup_menu()
    
    def _setup_menu(self):
        """设置菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="打开PDF 1...", command=lambda: self._browse_file(self.pdf1_path))
        file_menu.add_command(label="打开PDF 2...", command=lambda: self._browse_file(self.pdf2_path))
        file_menu.add_separator()
        file_menu.add_command(label="导出报告...", command=self._export_report, state=tk.DISABLED)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self._show_about)
    
    def _on_visual_frame_configure(self, event):
        """视觉差异框架配置事件"""
        self.visual_canvas.configure(scrollregion=self.visual_canvas.bbox("all"))
    
    def _browse_file(self, variable):
        """浏览文件"""
        file_path = filedialog.askopenfilename(
            title="选择PDF文件",
            filetypes=[("PDF文件", "*.pdf"), ("所有文件", "*.*")]
        )
        if file_path:
            variable.set(file_path)
    
    def _browse_save_file(self):
        """浏览保存文件"""
        default_name = f"pdf_diff_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        file_path = filedialog.asksaveasfilename(
            title="保存差异报告",
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF文件", "*.pdf"), ("所有文件", "*.*")]
        )
        if file_path:
            self.output_path.set(file_path)
    
    def _start_compare(self):
        """开始比较"""
        pdf1 = self.pdf1_path.get().strip()
        pdf2 = self.pdf2_path.get().strip()
        
        if not pdf1 or not pdf2:
            messagebox.showerror("错误", "请选择两个PDF文件进行比较")
            return
        
        if not Path(pdf1).exists():
            messagebox.showerror("错误", f"文件不存在: {pdf1}")
            return
        
        if not Path(pdf2).exists():
            messagebox.showerror("错误", f"文件不存在: {pdf2}")
            return
        
        self.compare_button.config(state=tk.DISABLED)
        self.status_label.config(text="正在比较...")
        self.progress_var.set(0)
        
        thread = threading.Thread(target=self._run_comparison, args=(pdf1, pdf2))
        thread.daemon = True
        thread.start()
    
    def _run_comparison(self, pdf1, pdf2):
        """运行比较（在线程中）"""
        try:
            compare_type = self.compare_type.get()
            output_type = self.output_type.get()
            
            self.text_diffs = []
            self.text_stats = {}
            self.visual_diffs = []
            self.visual_stats = {}
            
            if self.visual_comparator:
                self.visual_comparator.cleanup()
            
            progress_step = 0
            total_steps = 0
            
            if compare_type in ['text', 'both']:
                total_steps += 1
            if compare_type in ['visual', 'both']:
                total_steps += 1
            if output_type == 'pdf':
                total_steps += 1
            
            if compare_type in ['text', 'both']:
                self.root.after(0, lambda: self.status_label.config(text="正在提取文本..."))
                text_comparator = TextComparator()
                self.text_diffs, self.text_stats = text_comparator.compare_pdfs(pdf1, pdf2)
                
                progress_step += 1
                self.root.after(0, lambda: self.progress_var.set((progress_step / total_steps) * 100))
            
            if compare_type in ['visual', 'both']:
                self.root.after(0, lambda: self.status_label.config(text="正在进行视觉比较..."))
                self.visual_comparator = VisualComparator(dpi=150, threshold=0.01)
                self.visual_diffs, self.visual_stats = self.visual_comparator.compare_pdfs(pdf1, pdf2)
                
                progress_step += 1
                self.root.after(0, lambda: self.progress_var.set((progress_step / total_steps) * 100))
            
            if output_type == 'pdf':
                output_file = self.output_path.get().strip()
                if not output_file:
                    default_name = f"pdf_diff_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
                    output_file = str(Path(self.pdf1_path.get()).parent / default_name)
                    self.output_path.set(output_file)
                
                self.root.after(0, lambda: self.status_label.config(text="正在生成差异报告..."))
                diff_generator = DiffGenerator()
                
                include_visual = compare_type in ['visual', 'both']
                diff_generator.generate_diff_pdf(
                    output_path=output_file,
                    pdf1_path=pdf1,
                    pdf2_path=pdf2,
                    text_diffs=self.text_diffs,
                    text_stats=self.text_stats,
                    visual_diffs=self.visual_diffs if include_visual else None,
                    visual_stats=self.visual_stats if include_visual else None,
                    include_visual=include_visual
                )
                
                progress_step += 1
                self.root.after(0, lambda: self.progress_var.set((progress_step / total_steps) * 100))
                
                self.root.after(0, lambda: messagebox.showinfo("完成", f"差异报告已保存到:\n{output_file}"))
            
            self.root.after(0, lambda: self._update_results())
            
            self.root.after(0, lambda: self.status_label.config(text="比较完成"))
            self.root.after(0, lambda: self.compare_button.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.export_button.config(state=tk.NORMAL))
            
            if compare_type in ['text', 'both']:
                if self.text_stats.get('total_diffs', 0) > 0:
                    self.root.after(0, lambda: messagebox.showinfo("比较完成", 
                        f"发现 {self.text_stats['total_diffs']} 处文本差异\n"
                        f"涉及 {self.text_stats['pages_with_diffs']} 页"))
                else:
                    self.root.after(0, lambda: messagebox.showinfo("比较完成", "未发现文本差异"))
                    
        except Exception as e:
            self.root.after(0, lambda: messagebox.showerror("错误", f"比较过程中发生错误:\n{str(e)}"))
            self.root.after(0, lambda: self.status_label.config(text="比较失败"))
            self.root.after(0, lambda: self.compare_button.config(state=tk.NORMAL))
    
    def _update_results(self):
        """更新结果显示"""
        self._update_summary()
        self._update_text_diffs()
        self._update_visual_diffs()
    
    def _update_summary(self):
        """更新摘要显示"""
        self.summary_text.delete(1.0, tk.END)
        
        summary_lines = []
        summary_lines.append("=" * 60)
        summary_lines.append("PDF 比较报告摘要")
        summary_lines.append("=" * 60)
        summary_lines.append("")
        summary_lines.append(f"PDF 1: {self.pdf1_path.get()}")
        summary_lines.append(f"PDF 2: {self.pdf2_path.get()}")
        summary_lines.append(f"比较时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        summary_lines.append("")
        summary_lines.append("-" * 60)
        summary_lines.append("")
        
        if self.text_stats:
            summary_lines.append("【文本比较结果】")
            summary_lines.append("")
            summary_lines.append(f"  PDF 1 页数: {self.text_stats.get('total_pages_pdf1', 0)}")
            summary_lines.append(f"  PDF 2 页数: {self.text_stats.get('total_pages_pdf2', 0)}")
            summary_lines.append(f"  有差异的页数: {self.text_stats.get('pages_with_diffs', 0)}")
            summary_lines.append(f"  差异总数: {self.text_stats.get('total_diffs', 0)}")
            summary_lines.append(f"    - 新增行数: {self.text_stats.get('total_additions', 0)}")
            summary_lines.append(f"    - 删除行数: {self.text_stats.get('total_deletions', 0)}")
            summary_lines.append("")
        
        if self.visual_stats:
            summary_lines.append("-" * 60)
            summary_lines.append("")
            summary_lines.append("【视觉比较结果】")
            summary_lines.append("")
            summary_lines.append(f"  有视觉差异的页数: {self.visual_stats.get('pages_with_diffs', 0)}")
            summary_lines.append(f"  平均差异百分比: {self.visual_stats.get('avg_diff_percentage', 0):.2f}%")
            summary_lines.append("")
        
        summary_lines.append("=" * 60)
        
        self.summary_text.insert(tk.END, "\n".join(summary_lines))
    
    def _update_text_diffs(self):
        """更新文本差异显示"""
        self.text_diff_text.delete(1.0, tk.END)
        
        if not self.text_diffs or self.text_stats.get('total_diffs', 0) == 0:
            self.text_diff_text.insert(tk.END, "未发现文本差异", "normal")
            return
        
        for page_diff in self.text_diffs:
            if page_diff.total_diffs == 0:
                continue
            
            header = f"\n第 {page_diff.page_num} 页 - 差异数: {page_diff.total_diffs}\n"
            header += f"  新增: {page_diff.additions} 行, 删除: {page_diff.deletions} 行\n"
            header += "-" * 50 + "\n\n"
            
            self.text_diff_text.insert(tk.END, header, "header")
            
            for diff in page_diff.diffs:
                line_num = diff.line_num or "N/A"
                
                if diff.diff_type == 'addition':
                    prefix = f"+ [行 {line_num}] "
                    tag = "addition"
                elif diff.diff_type == 'deletion':
                    prefix = f"- [行 {line_num}] "
                    tag = "deletion"
                else:
                    prefix = f"  [行 {line_num}] "
                    tag = "normal"
                
                content = prefix + diff.content + "\n"
                self.text_diff_text.insert(tk.END, content, tag)
    
    def _update_visual_diffs(self):
        """更新视觉差异显示"""
        for widget in self.visual_inner_frame.winfo_children():
            widget.destroy()
        
        self.visual_image_labels = []
        self.visual_images = []
        
        if not self.visual_diffs:
            label = ttk.Label(self.visual_inner_frame, text="未进行视觉比较或未发现视觉差异", font=("Arial", 12))
            label.pack(pady=20)
            return
        
        has_visual_diff = any(v.has_diff for v in self.visual_diffs)
        
        if not has_visual_diff:
            label = ttk.Label(self.visual_inner_frame, text="未发现视觉差异", font=("Arial", 12))
            label.pack(pady=20)
            return
        
        title = ttk.Label(self.visual_inner_frame, text="视觉差异详情", font=("Arial", 14, "bold"))
        title.pack(pady=10)
        
        for visual_diff in self.visual_diffs:
            if not visual_diff.has_diff:
                continue
            
            page_frame = ttk.LabelFrame(self.visual_inner_frame, text=f"第 {visual_diff.page_num} 页", padding="10")
            page_frame.pack(fill=tk.X, padx=10, pady=10)
            
            info_text = f"差异百分比: {visual_diff.diff_percentage:.2f}%"
            if visual_diff.diff_regions:
                info_text += f" | 检测到 {len(visual_diff.diff_regions)} 个差异区域"
            
            info_label = ttk.Label(page_frame, text=info_text, font=("Arial", 10, "bold"))
            info_label.pack(anchor=tk.W)
            
            if visual_diff.diff_image_path and os.path.exists(visual_diff.diff_image_path):
                try:
                    from PIL import Image, ImageTk
                    
                    pil_img = Image.open(visual_diff.diff_image_path)
                    
                    max_width = 800
                    if pil_img.width > max_width:
                        ratio = max_width / pil_img.width
                        new_height = int(pil_img.height * ratio)
                        pil_img = pil_img.resize((max_width, new_height), Image.Resampling.LANCZOS)
                    
                    tk_img = ImageTk.PhotoImage(pil_img)
                    self.visual_images.append(tk_img)
                    
                    img_label = ttk.Label(page_frame, image=tk_img)
                    img_label.pack(pady=10)
                    self.visual_image_labels.append(img_label)
                except Exception as e:
                    error_label = ttk.Label(page_frame, text=f"无法加载图像: {str(e)}", foreground="red")
                    error_label.pack(pady=10)
            else:
                note_label = ttk.Label(page_frame, text="此页面仅存在于其中一个PDF文件中")
                note_label.pack(pady=10)
    
    def _clear_results(self):
        """清除结果"""
        self.summary_text.delete(1.0, tk.END)
        self.text_diff_text.delete(1.0, tk.END)
        
        for widget in self.visual_inner_frame.winfo_children():
            widget.destroy()
        
        self.visual_image_labels = []
        self.visual_images = []
        
        self.text_diffs = []
        self.text_stats = {}
        self.visual_diffs = []
        self.visual_stats = {}
        
        if self.visual_comparator:
            self.visual_comparator.cleanup()
            self.visual_comparator = None
        
        self.status_label.config(text="就绪")
        self.progress_var.set(0)
        self.export_button.config(state=tk.DISABLED)
    
    def _export_report(self):
        """导出报告"""
        if not self.text_diffs and not self.visual_diffs:
            messagebox.showwarning("警告", "没有可导出的比较结果")
            return
        
        output_file = filedialog.asksaveasfilename(
            title="保存差异报告",
            defaultextension=".pdf",
            initialfile=f"pdf_diff_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
            filetypes=[("PDF文件", "*.pdf"), ("所有文件", "*.*")]
        )
        
        if not output_file:
            return
        
        try:
            diff_generator = DiffGenerator()
            
            compare_type = self.compare_type.get()
            include_visual = compare_type in ['visual', 'both'] and self.visual_diffs
            
            diff_generator.generate_diff_pdf(
                output_path=output_file,
                pdf1_path=self.pdf1_path.get(),
                pdf2_path=self.pdf2_path.get(),
                text_diffs=self.text_diffs,
                text_stats=self.text_stats or {},
                visual_diffs=self.visual_diffs if include_visual else None,
                visual_stats=self.visual_stats if include_visual else None,
                include_visual=include_visual
            )
            
            messagebox.showinfo("完成", f"差异报告已保存到:\n{output_file}")
        except Exception as e:
            messagebox.showerror("错误", f"导出报告失败:\n{str(e)}")
    
    def _show_about(self):
        """显示关于对话框"""
        messagebox.showinfo(
            "关于",
            "PDF 文件比较工具 v1.0\n\n"
            "功能:\n"
            "- 文本内容比较\n"
            "- 视觉内容比较\n"
            "- 生成PDF差异报告\n\n"
            "使用的库:\n"
            "- PyPDF2 (文本提取)\n"
            "- pdf2image (PDF转图像)\n"
            "- Pillow (图像处理)\n"
            "- reportlab (PDF生成)"
        )


def main():
    """主函数"""
    root = tk.Tk()
    app = PDFComparatorGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
