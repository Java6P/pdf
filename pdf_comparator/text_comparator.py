import PyPDF2
import difflib
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from natsort import natsorted


@dataclass
class TextDiff:
    """文本差异数据类"""
    page_num: int
    diff_type: str  
    content: str
    line_num: Optional[int] = None
    context: Optional[str] = None


@dataclass
class PageTextDiff:
    """页面文本差异数据类"""
    page_num: int
    total_diffs: int = 0
    additions: int = 0
    deletions: int = 0
    modifications: int = 0
    diffs: List[TextDiff] = field(default_factory=list)


class TextComparator:
    """PDF文本比较器"""
    
    def __init__(self):
        self.differ = difflib.Differ()
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[Tuple[int, str]]:
        """
        从PDF文件中提取文本
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            包含(页码, 文本内容)的列表
        """
        pages_text = []
        try:
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                for page_num, page in enumerate(reader.pages, 1):
                    text = page.extract_text() or ""
                    pages_text.append((page_num, text))
        except Exception as e:
            raise Exception(f"读取PDF文件失败: {str(e)}")
        
        return pages_text
    
    def compare_texts(self, text1: str, text2: str, page_num: int) -> PageTextDiff:
        """
        比较两个文本内容
        
        Args:
            text1: 第一个PDF的文本
            text2: 第二个PDF的文本
            page_num: 页码
            
        Returns:
            PageTextDiff对象，包含所有差异信息
        """
        lines1 = text1.splitlines()
        lines2 = text2.splitlines()
        
        page_diff = PageTextDiff(page_num=page_num)
        
        diff = list(self.differ.compare(lines1, lines2))
        
        line_num_1 = 0
        line_num_2 = 0
        
        for diff_line in diff:
            prefix = diff_line[:2]
            content = diff_line[2:].rstrip()
            
            if prefix == '  ':
                line_num_1 += 1
                line_num_2 += 1
            elif prefix == '+ ':
                line_num_2 += 1
                page_diff.additions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='addition',
                    content=content,
                    line_num=line_num_2
                ))
            elif prefix == '- ':
                line_num_1 += 1
                page_diff.deletions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='deletion',
                    content=content,
                    line_num=line_num_1
                ))
            elif prefix == '? ':
                pass
        
        return page_diff
    
    def compare_pdfs(self, pdf1_path: str, pdf2_path: str) -> Tuple[List[PageTextDiff], dict]:
        """
        比较两个PDF文件的文本内容
        
        Args:
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            
        Returns:
            包含页面差异列表和统计信息的元组
        """
        pdf1_pages = self.extract_text_from_pdf(pdf1_path)
        pdf2_pages = self.extract_text_from_pdf(pdf2_path)
        
        all_diffs = []
        stats = {
            'total_pages_pdf1': len(pdf1_pages),
            'total_pages_pdf2': len(pdf2_pages),
            'pages_with_diffs': 0,
            'total_additions': 0,
            'total_deletions': 0,
            'total_modifications': 0,
            'total_diffs': 0
        }
        
        max_pages = max(len(pdf1_pages), len(pdf2_pages))
        
        for i in range(max_pages):
            page_num = i + 1
            
            if i < len(pdf1_pages) and i < len(pdf2_pages):
                _, text1 = pdf1_pages[i]
                _, text2 = pdf2_pages[i]
                page_diff = self.compare_texts(text1, text2, page_num)
            elif i < len(pdf1_pages):
                page_diff = PageTextDiff(page_num=page_num)
                page_diff.deletions = 1
                page_diff.total_diffs = 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='deletion',
                    content='[页面不存在于第二个PDF中]'
                ))
            else:
                page_diff = PageTextDiff(page_num=page_num)
                page_diff.additions = 1
                page_diff.total_diffs = 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='addition',
                    content='[页面新增到第二个PDF中]'
                ))
            
            if page_diff.total_diffs > 0:
                stats['pages_with_diffs'] += 1
            
            stats['total_additions'] += page_diff.additions
            stats['total_deletions'] += page_diff.deletions
            stats['total_modifications'] += page_diff.modifications
            stats['total_diffs'] += page_diff.total_diffs
            
            all_diffs.append(page_diff)
        
        return all_diffs, stats
    
    def generate_html_diff(self, pdf1_path: str, pdf2_path: str) -> str:
        """
        生成HTML格式的差异报告
        
        Args:
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            
        Returns:
            HTML格式的差异报告
        """
        pdf1_pages = self.extract_text_from_pdf(pdf1_path)
        pdf2_pages = self.extract_text_from_pdf(pdf2_path)
        
        html_parts = [
            '<!DOCTYPE html>',
            '<html>',
            '<head>',
            '<meta charset="UTF-8">',
            '<title>PDF文本差异报告</title>',
            '<style>',
            'body { font-family: Arial, sans-serif; margin: 20px; }',
            '.diff-container { border: 1px solid #ddd; margin: 10px 0; }',
            '.diff-header { background: #f5f5f5; padding: 10px; font-weight: bold; }',
            '.diff-content { padding: 10px; font-family: monospace; white-space: pre-wrap; }',
            '.addition { background: #dfd; color: #000; }',
            '.deletion { background: #fdd; color: #000; }',
            '.unchanged { color: #666; }',
            '</style>',
            '</head>',
            '<body>',
            '<h1>PDF文本差异报告</h1>',
            f'<p>比较文件: {pdf1_path} vs {pdf2_path}</p>'
        ]
        
        max_pages = max(len(pdf1_pages), len(pdf2_pages))
        
        for i in range(max_pages):
            page_num = i + 1
            
            if i < len(pdf1_pages) and i < len(pdf2_pages):
                _, text1 = pdf1_pages[i]
                _, text2 = pdf2_pages[i]
                
                lines1 = text1.splitlines()
                lines2 = text2.splitlines()
                
                diff_html = difflib.HtmlDiff().make_file(lines1, lines2, fromdesc='PDF 1', todesc='PDF 2')
                
                html_parts.append(f'<h2>第 {page_num} 页</h2>')
                html_parts.append(diff_html)
            elif i < len(pdf1_pages):
                html_parts.append(f'<div class="diff-container">')
                html_parts.append(f'<div class="diff-header">第 {page_num} 页 - 仅在PDF 1中存在</div>')
                html_parts.append('</div>')
            else:
                html_parts.append(f'<div class="diff-container">')
                html_parts.append(f'<div class="diff-header">第 {page_num} 页 - 仅在PDF 2中存在</div>')
                html_parts.append('</div>')
        
        html_parts.append('</body>')
        html_parts.append('</html>')
        
        return '\n'.join(html_parts)
