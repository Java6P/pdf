import os
import sys
from typing import List, Optional
from pathlib import Path
from datetime import datetime

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
        Image, PageBreak, KeepTogether
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False

from .text_comparator import PageTextDiff, TextDiff
from .visual_comparator import VisualDiff


class ChineseFontManager:
    """中文字体管理器"""
    
    FONT_NAMES = {
        'windows': [
            ('msyh', 'msyh.ttc', '微软雅黑'),
            ('simhei', 'simhei.ttf', '黑体'),
            ('simsun', 'simsun.ttc', '宋体'),
            ('simkai', 'simkai.ttf', '楷体'),
        ],
        'linux': [
            ('wqy-microhei', 'wqy-microhei.ttc', '文泉驿微米黑'),
            ('wqy-zenhei', 'wqy-zenhei.ttc', '文泉驿正黑'),
            ('uming', 'uming.ttc', 'AR PL UMing'),
        ],
        'darwin': [
            ('PingFang', 'PingFang.ttc', '苹方'),
            ('Heiti', 'STHeiti Light.ttc', '黑体'),
        ]
    }
    
    def __init__(self):
        self.font_name = None
        self.font_bold_name = None
        self.font_mono_name = None
        self._register_fonts()
    
    def _get_system_font_dirs(self):
        """获取系统字体目录"""
        system = sys.platform.lower()
        
        font_dirs = []
        
        if system.startswith('win'):
            windir = os.environ.get('WINDIR', 'C:\\Windows')
            font_dirs.append(os.path.join(windir, 'Fonts'))
        elif system.startswith('linux'):
            font_dirs.extend([
                '/usr/share/fonts',
                '/usr/local/share/fonts',
                os.path.expanduser('~/.fonts'),
            ])
        elif system == 'darwin':
            font_dirs.extend([
                '/Library/Fonts',
                '/System/Library/Fonts',
                os.path.expanduser('~/Library/Fonts'),
            ])
        
        return font_dirs
    
    def _find_font_file(self, font_filename: str) -> Optional[str]:
        """查找字体文件"""
        font_dirs = self._get_system_font_dirs()
        
        for font_dir in font_dirs:
            if not os.path.isdir(font_dir):
                continue
            
            for root, dirs, files in os.walk(font_dir):
                if font_filename in files:
                    return os.path.join(root, font_filename)
                
                for ext in ['.ttf', '.ttc', '.otf']:
                    if font_filename.lower().endswith(ext):
                        base = font_filename[:-len(ext)]
                    else:
                        base = font_filename
                    
                    test_name = base + ext
                    if test_name in files:
                        return os.path.join(root, test_name)
                    test_name_lower = test_name.lower()
                    for f in files:
                        if f.lower() == test_name_lower:
                            return os.path.join(root, f)
        
        return None
    
    def _register_fonts(self):
        """注册中文字体"""
        system = sys.platform.lower()
        
        if system.startswith('win'):
            font_list = self.FONT_NAMES['windows']
        elif system.startswith('linux'):
            font_list = self.FONT_NAMES['linux']
        elif system == 'darwin':
            font_list = self.FONT_NAMES['darwin']
        else:
            font_list = []
        
        for font_alias, font_file, font_desc in font_list:
            font_path = self._find_font_file(font_file)
            if font_path:
                try:
                    pdfmetrics.registerFont(TTFont(font_alias, font_path))
                    
                    if self.font_name is None:
                        self.font_name = font_alias
                        self.font_bold_name = font_alias
                    
                    print(f"已注册中文字体: {font_desc} ({font_path})")
                except Exception as e:
                    print(f"注册字体 {font_desc} 失败: {e}")
                    continue
        
        if self.font_name is None:
            print("警告: 未找到支持中文的字体，将使用默认字体。中文可能无法正常显示。")
            self.font_name = 'Helvetica'
            self.font_bold_name = 'Helvetica-Bold'
            self.font_mono_name = 'Courier'
        else:
            self.font_mono_name = self.font_name
    
    def get_font_name(self):
        """获取普通字体名称"""
        return self.font_name
    
    def get_bold_font_name(self):
        """获取粗体字体名称"""
        return self.font_bold_name
    
    def get_mono_font_name(self):
        """获取等宽字体名称"""
        return self.font_mono_name


class DiffGenerator:
    """差异报告生成器"""
    
    _font_manager = None
    
    def __init__(self):
        if not REPORTLAB_AVAILABLE:
            raise ImportError("reportlab库未安装，请运行: pip install reportlab")
        
        if DiffGenerator._font_manager is None:
            DiffGenerator._font_manager = ChineseFontManager()
        
        self.font_manager = DiffGenerator._font_manager
        self.styles = getSampleStyleSheet()
        self._setup_styles()
    
    def _setup_styles(self):
        """设置自定义样式"""
        font_name = self.font_manager.get_font_name()
        bold_font_name = self.font_manager.get_bold_font_name()
        mono_font_name = self.font_manager.get_mono_font_name()
        
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Title'],
            fontName=bold_font_name,
            fontSize=24,
            spaceAfter=30,
            textColor=colors.HexColor('#1a5276')
        )
        
        self.heading_style = ParagraphStyle(
            'CustomHeading',
            parent=self.styles['Heading2'],
            fontName=bold_font_name,
            fontSize=16,
            spaceBefore=20,
            spaceAfter=10,
            textColor=colors.HexColor('#2874a6')
        )
        
        self.subheading_style = ParagraphStyle(
            'CustomSubHeading',
            parent=self.styles['Heading3'],
            fontName=bold_font_name,
            fontSize=14,
            spaceBefore=15,
            spaceAfter=8,
            textColor=colors.HexColor('#5499c7')
        )
        
        self.normal_style = ParagraphStyle(
            'CustomNormal',
            parent=self.styles['Normal'],
            fontName=font_name,
            fontSize=10,
            spaceBefore=3,
            spaceAfter=3,
            leading=14
        )
        
        self.code_style = ParagraphStyle(
            'CodeStyle',
            parent=self.styles['Code'],
            fontName=mono_font_name,
            fontSize=9,
            leading=12,
            spaceBefore=2,
            spaceAfter=2
        )
        
        self.addition_style = ParagraphStyle(
            'AdditionStyle',
            parent=self.code_style,
            textColor=colors.green,
            backColor=colors.HexColor('#e8f5e9')
        )
        
        self.deletion_style = ParagraphStyle(
            'DeletionStyle',
            parent=self.code_style,
            textColor=colors.red,
            backColor=colors.HexColor('#ffebee')
        )
    
    def generate_diff_pdf(self, output_path: str, pdf1_path: str, pdf2_path: str,
                          text_diffs: List[PageTextDiff], text_stats: dict,
                          visual_diffs: Optional[List[VisualDiff]] = None,
                          visual_stats: Optional[dict] = None,
                          include_visual: bool = False) -> str:
        """
        生成包含差异信息的PDF报告
        
        Args:
            output_path: 输出PDF文件路径
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            text_diffs: 文本差异列表
            text_stats: 文本统计信息
            visual_diffs: 视觉差异列表（可选）
            visual_stats: 视觉统计信息（可选）
            include_visual: 是否包含视觉比较结果
            
        Returns:
            输出文件路径
        """
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=36,
            leftMargin=36,
            topMargin=36,
            bottomMargin=36
        )
        
        story = []
        
        story = self._add_header(story, pdf1_path, pdf2_path)
        
        story = self._add_summary(story, text_stats, visual_stats, include_visual)
        
        if text_stats['total_diffs'] > 0:
            story = self._add_text_diffs(story, text_diffs)
        
        if include_visual and visual_diffs:
            has_visual_diffs = any(v.has_diff for v in visual_diffs)
            if has_visual_diffs:
                story.append(PageBreak())
                story = self._add_visual_diffs(story, visual_diffs)
        
        doc.build(story)
        
        return output_path
    
    def _add_header(self, story: list, pdf1_path: str, pdf2_path: str) -> list:
        """添加报告头部"""
        title = Paragraph("PDF 差异比较报告", self.title_style)
        story.append(title)
        
        generated_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        time_para = Paragraph(f"生成时间: {generated_time}", self.normal_style)
        story.append(time_para)
        
        story.append(Spacer(1, 20))
        
        file_info_data = [
            ['文件', '路径'],
            ['PDF 1', pdf1_path],
            ['PDF 2', pdf2_path]
        ]
        
        file_table = Table(file_info_data, colWidths=[1*inch, 5.5*inch])
        file_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a5276')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), self.font_manager.get_bold_font_name()),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('FONTNAME', (0, 1), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#f8f9fa')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#dee2e6')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(file_table)
        
        story.append(Spacer(1, 30))
        
        return story
    
    def _add_summary(self, story: list, text_stats: dict, 
                     visual_stats: Optional[dict], include_visual: bool) -> list:
        """添加摘要信息"""
        summary_title = Paragraph("比较摘要", self.heading_style)
        story.append(summary_title)
        
        story.append(Spacer(1, 10))
        
        summary_data = [
            ['项目', '数值'],
            ['PDF 1 总页数', str(text_stats['total_pages_pdf1'])],
            ['PDF 2 总页数', str(text_stats['total_pages_pdf2'])],
            ['有差异的页数', str(text_stats['pages_with_diffs'])],
        ]
        
        if text_stats['total_diffs'] > 0:
            summary_data.extend([
                ['文本差异总数', str(text_stats['total_diffs'])],
                ['  - 新增行数', str(text_stats['total_additions'])],
                ['  - 删除行数', str(text_stats['total_deletions'])],
            ])
        
        if include_visual and visual_stats:
            summary_data.extend([
                ['视觉差异页数', str(visual_stats['pages_with_diffs'])],
                ['平均差异百分比', f"{visual_stats['avg_diff_percentage']:.2f}%"],
            ])
        
        summary_table = Table(summary_data, colWidths=[2*inch, 3*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2874a6')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), self.font_manager.get_bold_font_name()),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('FONTNAME', (0, 1), (-1, -1), self.font_manager.get_font_name()),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#dee2e6')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        story.append(summary_table)
        
        story.append(Spacer(1, 20))
        
        return story
    
    def _add_text_diffs(self, story: list, text_diffs: List[PageTextDiff]) -> list:
        """添加文本差异详情"""
        text_diff_title = Paragraph("文本差异详情", self.heading_style)
        story.append(text_diff_title)
        
        story.append(Spacer(1, 10))
        
        for page_diff in text_diffs:
            if page_diff.total_diffs == 0:
                continue
            
            page_title = Paragraph(
                f"第 {page_diff.page_num} 页 - "
                f"差异数: {page_diff.total_diffs} "
                f"(新增: {page_diff.additions}, 删除: {page_diff.deletions})",
                self.subheading_style
            )
            story.append(page_title)
            
            story.append(Spacer(1, 5))
            
            diff_content = []
            for diff in page_diff.diffs:
                line_num = diff.line_num or "N/A"
                
                if diff.diff_type == 'addition':
                    prefix = "+ "
                    style = self.addition_style
                elif diff.diff_type == 'deletion':
                    prefix = "- "
                    style = self.deletion_style
                else:
                    prefix = "  "
                    style = self.code_style
                
                content = f"{prefix}[行 {line_num}] {self._escape_html(diff.content)}"
                diff_content.append(Paragraph(content, style))
            
            for para in diff_content:
                story.append(para)
            
            story.append(Spacer(1, 15))
        
        return story
    
    def _add_visual_diffs(self, story: list, visual_diffs: List[VisualDiff]) -> list:
        """添加视觉差异详情"""
        visual_diff_title = Paragraph("视觉差异详情", self.heading_style)
        story.append(visual_diff_title)
        
        story.append(Spacer(1, 10))
        
        for visual_diff in visual_diffs:
            if not visual_diff.has_diff:
                continue
            
            page_title = Paragraph(
                f"第 {visual_diff.page_num} 页 - "
                f"差异百分比: {visual_diff.diff_percentage:.2f}%",
                self.subheading_style
            )
            story.append(page_title)
            
            story.append(Spacer(1, 5))
            
            if visual_diff.diff_image_path and os.path.exists(visual_diff.diff_image_path):
                try:
                    img = Image(visual_diff.diff_image_path)
                    
                    page_width = 7.5 * inch
                    page_height = 9 * inch
                    
                    img_ratio = img.imageWidth / img.imageHeight
                    page_ratio = page_width / page_height
                    
                    if img_ratio > page_ratio:
                        new_width = page_width
                        new_height = new_width / img_ratio
                    else:
                        new_height = page_height
                        new_width = new_height * img_ratio
                    
                    img.drawWidth = new_width
                    img.drawHeight = new_height
                    
                    story.append(img)
                    story.append(Spacer(1, 10))
                    
                    if visual_diff.diff_regions:
                        regions_para = Paragraph(
                            f"检测到 {len(visual_diff.diff_regions)} 个差异区域",
                            self.normal_style
                        )
                        story.append(regions_para)
                        story.append(Spacer(1, 5))
                except Exception as e:
                    error_para = Paragraph(
                        f"无法加载差异图像: {str(e)}",
                        self.normal_style
                    )
                    story.append(error_para)
            else:
                note_para = Paragraph(
                    "此页面仅存在于其中一个PDF文件中",
                    self.normal_style
                )
                story.append(note_para)
            
            story.append(Spacer(1, 15))
        
        return story
    
    def _escape_html(self, text: str) -> str:
        """转义HTML特殊字符"""
        if not text:
            return ""
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text
    
    def generate_simple_diff_pdf(self, output_path: str, pdf1_path: str, pdf2_path: str,
                                 diff_type: str = 'text') -> str:
        """
        生成简化版差异PDF（仅用于快速比较）
        
        Args:
            output_path: 输出PDF文件路径
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            diff_type: 比较类型 ('text', 'visual', 'both')
            
        Returns:
            输出文件路径
        """
        from .text_comparator import TextComparator
        from .visual_comparator import VisualComparator
        
        text_diffs = []
        text_stats = {'total_diffs': 0, 'pages_with_diffs': 0, 
                      'total_pages_pdf1': 0, 'total_pages_pdf2': 0,
                      'total_additions': 0, 'total_deletions': 0, 'total_modifications': 0}
        
        visual_diffs = []
        visual_stats = None
        
        if diff_type in ['text', 'both']:
            text_comparator = TextComparator()
            text_diffs, text_stats = text_comparator.compare_pdfs(pdf1_path, pdf2_path)
        
        if diff_type in ['visual', 'both']:
            visual_comparator = VisualComparator()
            visual_diffs, visual_stats = visual_comparator.compare_pdfs(pdf1_path, pdf2_path)
            visual_comparator.cleanup()
        
        include_visual = diff_type in ['visual', 'both']
        
        return self.generate_diff_pdf(
            output_path=output_path,
            pdf1_path=pdf1_path,
            pdf2_path=pdf2_path,
            text_diffs=text_diffs,
            text_stats=text_stats,
            visual_diffs=visual_diffs,
            visual_stats=visual_stats,
            include_visual=include_visual
        )
