import re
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


class TextExtractor:
    """多库文本提取器"""
    
    def __init__(self):
        self.extractors = []
        self._init_extractors()
    
    def _init_extractors(self):
        """初始化所有可用的文本提取器"""
        if self._test_pypdf2():
            self.extractors.append(('pypdf2', self._extract_with_pypdf2))
        
        if self._test_pdfplumber():
            self.extractors.append(('pdfplumber', self._extract_with_pdfplumber))
        
        if self._test_pymupdf():
            self.extractors.append(('pymupdf', self._extract_with_pymupdf))
        
        if not self.extractors:
            raise ImportError("没有可用的PDF文本提取库，请安装至少一个: PyPDF2, pdfplumber, pymupdf")
    
    def _test_pypdf2(self) -> bool:
        """测试PyPDF2是否可用"""
        try:
            import PyPDF2
            return True
        except ImportError:
            return False
    
    def _test_pdfplumber(self) -> bool:
        """测试pdfplumber是否可用"""
        try:
            import pdfplumber
            return True
        except ImportError:
            return False
    
    def _test_pymupdf(self) -> bool:
        """测试pymupdf是否可用"""
        try:
            import fitz
            return True
        except ImportError:
            return False
    
    def _extract_with_pypdf2(self, pdf_path: str) -> List[Tuple[int, str]]:
        """使用PyPDF2提取文本"""
        import PyPDF2
        pages_text = []
        try:
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                for page_num, page in enumerate(reader.pages, 1):
                    text = page.extract_text() or ""
                    pages_text.append((page_num, text))
        except Exception as e:
            print(f"PyPDF2提取失败: {e}")
            return []
        return pages_text
    
    def _extract_with_pdfplumber(self, pdf_path: str) -> List[Tuple[int, str]]:
        """使用pdfplumber提取文本"""
        import pdfplumber
        pages_text = []
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text() or ""
                    pages_text.append((page_num, text))
        except Exception as e:
            print(f"pdfplumber提取失败: {e}")
            return []
        return pages_text
    
    def _extract_with_pymupdf(self, pdf_path: str) -> List[Tuple[int, str]]:
        """使用pymupdf (fitz)提取文本"""
        import fitz
        pages_text = []
        try:
            doc = fitz.open(pdf_path)
            for page_num, page in enumerate(doc, 1):
                text = page.get_text() or ""
                pages_text.append((page_num, text))
            doc.close()
        except Exception as e:
            print(f"pymupdf提取失败: {e}")
            return []
        return pages_text
    
    def _evaluate_text_quality(self, pages_text: List[Tuple[int, str]]) -> float:
        """评估文本提取质量"""
        if not pages_text:
            return 0.0
        
        total_chars = 0
        meaningful_chars = 0
        total_pages = len(pages_text)
        non_empty_pages = 0
        
        for page_num, text in pages_text:
            if text.strip():
                non_empty_pages += 1
                total_chars += len(text)
                
                for char in text:
                    if char.isalnum() or char in '，。、；：""''（）【】《》！？,.?!;:"\'()[]{}':
                        meaningful_chars += 1
        
        if total_pages == 0:
            return 0.0
        
        non_empty_ratio = non_empty_pages / total_pages
        
        if total_chars > 0:
            meaningful_ratio = meaningful_chars / total_chars
        else:
            meaningful_ratio = 0.0
        
        avg_chars_per_page = total_chars / total_pages if total_pages > 0 else 0
        
        density_score = min(avg_chars_per_page / 500, 1.0)
        
        quality_score = (
            non_empty_ratio * 0.4 +
            meaningful_ratio * 0.3 +
            density_score * 0.3
        )
        
        return quality_score
    
    def extract_text(self, pdf_path: str) -> Tuple[List[Tuple[int, str]], str]:
        """
        提取PDF文本，自动选择最佳提取库
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            (页面文本列表, 使用的提取器名称)
        """
        best_result = []
        best_quality = -1
        best_extractor = 'none'
        
        for extractor_name, extract_func in self.extractors:
            try:
                result = extract_func(pdf_path)
                quality = self._evaluate_text_quality(result)
                
                print(f"提取器 {extractor_name} 质量评分: {quality:.2f}")
                
                if quality > best_quality:
                    best_quality = quality
                    best_result = result
                    best_extractor = extractor_name
                    
            except Exception as e:
                print(f"提取器 {extractor_name} 出错: {e}")
                continue
        
        if best_quality < 0.1:
            print(f"警告: 所有提取器的文本质量都较低 (最佳评分: {best_quality:.2f})")
            print("这可能是扫描版PDF或文本加密的PDF")
        
        print(f"选择提取器: {best_extractor} (质量评分: {best_quality:.2f})")
        
        return best_result, best_extractor


class TextNormalizer:
    """文本规范化器"""
    
    @staticmethod
    def normalize(text: str, aggressive: bool = False) -> str:
        """
        规范化文本
        
        Args:
            text: 原始文本
            aggressive: 是否进行激进规范化（去除所有空白、标点等）
            
        Returns:
            规范化后的文本
        """
        if not text:
            return ""
        
        text = text.replace('\u3000', ' ')
        text = text.replace('\xa0', ' ')
        text = text.replace('\u200b', '')
        text = text.replace('\u200e', '')
        text = text.replace('\u200f', '')
        
        text = text.replace('Ａ', 'A').replace('Ｂ', 'B').replace('Ｃ', 'C')
        text = text.replace('Ｄ', 'D').replace('Ｅ', 'E').replace('Ｆ', 'F')
        text = text.replace('Ｇ', 'G').replace('Ｈ', 'H').replace('Ｉ', 'I')
        text = text.replace('Ｊ', 'J').replace('Ｋ', 'K').replace('Ｌ', 'L')
        text = text.replace('Ｍ', 'M').replace('Ｎ', 'N').replace('Ｏ', 'O')
        text = text.replace('Ｐ', 'P').replace('Ｑ', 'Q').replace('Ｒ', 'R')
        text = text.replace('Ｓ', 'S').replace('Ｔ', 'T').replace('Ｕ', 'U')
        text = text.replace('Ｖ', 'V').replace('Ｗ', 'W').replace('Ｘ', 'X')
        text = text.replace('Ｙ', 'Y').replace('Ｚ', 'Z')
        text = text.replace('ａ', 'a').replace('ｂ', 'b').replace('ｃ', 'c')
        text = text.replace('ｄ', 'd').replace('ｅ', 'e').replace('ｆ', 'f')
        text = text.replace('ｇ', 'g').replace('ｈ', 'h').replace('ｉ', 'i')
        text = text.replace('ｊ', 'j').replace('ｋ', 'k').replace('ｌ', 'l')
        text = text.replace('ｍ', 'm').replace('ｎ', 'n').replace('ｏ', 'o')
        text = text.replace('ｐ', 'p').replace('ｑ', 'q').replace('ｒ', 'r')
        text = text.replace('ｓ', 's').replace('ｔ', 't').replace('ｕ', 'u')
        text = text.replace('ｖ', 'v').replace('ｗ', 'w').replace('ｘ', 'x')
        text = text.replace('ｙ', 'y').replace('ｚ', 'z')
        text = text.replace('０', '0').replace('１', '1').replace('２', '2')
        text = text.replace('３', '3').replace('４', '4').replace('５', '5')
        text = text.replace('６', '6').replace('７', '7').replace('８', '8')
        text = text.replace('９', '9')
        
        if aggressive:
            text = re.sub(r'\s+', '', text)
            text = re.sub(r'[^\w\u4e00-\u9fa5]', '', text)
        else:
            text = re.sub(r'[ \t]+', ' ', text)
            text = re.sub(r'\n\s*\n', '\n\n', text)
            text = re.sub(r' +\n', '\n', text)
            text = re.sub(r'\n +', '\n', text)
        
        return text.strip()
    
    @staticmethod
    def normalize_lines(lines: List[str]) -> List[str]:
        """规范化行列表"""
        normalized = []
        for line in lines:
            normalized_line = TextNormalizer.normalize(line)
            if normalized_line:
                normalized.append(normalized_line)
        return normalized


class AdvancedTextComparer:
    """高级文本比较器"""
    
    def __init__(self):
        self.differ = difflib.Differ()
    
    def compare_with_sequence_matcher(self, text1: str, text2: str) -> List[Tuple[str, str, int, int]]:
        """
        使用SequenceMatcher进行更细粒度的比较
        
        Returns:
            列表元素: (操作类型, 内容, 起始位置, 结束位置)
            操作类型: 'equal', 'insert', 'delete', 'replace'
        """
        matcher = difflib.SequenceMatcher(None, text1, text2)
        diffs = []
        
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                diffs.append(('equal', text1[i1:i2], i1, i2))
            elif tag == 'insert':
                diffs.append(('insert', text2[j1:j2], j1, j2))
            elif tag == 'delete':
                diffs.append(('delete', text1[i1:i2], i1, i2))
            elif tag == 'replace':
                diffs.append(('delete', text1[i1:i2], i1, i2))
                diffs.append(('insert', text2[j1:j2], j1, j2))
        
        return diffs
    
    def compare_lines_advanced(self, lines1: List[str], lines2: List[str]) -> List[Tuple[str, str, Optional[int], Optional[int]]]:
        """
        高级行比较，处理行内差异
        
        Returns:
            列表元素: (操作类型, 内容, 原行号, 新行号)
        """
        diffs = []
        line_num1 = 0
        line_num2 = 0
        
        matcher = difflib.SequenceMatcher(None, lines1, lines2)
        
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                for i in range(i1, i2):
                    line_num1 += 1
                    line_num2 += 1
                    diffs.append(('equal', lines1[i], line_num1, line_num2))
            
            elif tag == 'insert':
                for j in range(j1, j2):
                    line_num2 += 1
                    diffs.append(('insert', lines2[j], None, line_num2))
            
            elif tag == 'delete':
                for i in range(i1, i2):
                    line_num1 += 1
                    diffs.append(('delete', lines1[i], line_num1, None))
            
            elif tag == 'replace':
                for i in range(i1, i2):
                    line_num1 += 1
                    diffs.append(('delete', lines1[i], line_num1, None))
                
                for j in range(j1, j2):
                    line_num2 += 1
                    diffs.append(('insert', lines2[j], None, line_num2))
        
        return diffs


class TextComparator:
    """增强版PDF文本比较器"""
    
    def __init__(self):
        self.extractor = TextExtractor()
        self.normalizer = TextNormalizer()
        self.comparer = AdvancedTextComparer()
        self.differ = difflib.Differ()
        
        self.extractor1_name = 'none'
        self.extractor2_name = 'none'
        self.text_quality1 = 0.0
        self.text_quality2 = 0.0
    
    def extract_text_from_pdf(self, pdf_path: str) -> List[Tuple[int, str]]:
        """
        从PDF文件中提取文本（多库自动选择）
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            包含(页码, 文本内容)的列表
        """
        pages_text, extractor_name = self.extractor.extract_text(pdf_path)
        
        if '1' in str(id(self)) or self.extractor1_name == 'none':
            self.extractor1_name = extractor_name
            self.text_quality1 = self.extractor._evaluate_text_quality(pages_text)
        else:
            self.extractor2_name = extractor_name
            self.text_quality2 = self.extractor._evaluate_text_quality(pages_text)
        
        return pages_text
    
    def compare_texts(self, text1: str, text2: str, page_num: int) -> PageTextDiff:
        """
        比较两个文本内容（增强版）
        
        Args:
            text1: 第一个PDF的文本
            text2: 第二个PDF的文本
            page_num: 页码
            
        Returns:
            PageTextDiff对象，包含所有差异信息
        """
        page_diff = PageTextDiff(page_num=page_num)
        
        text1 = self.normalizer.normalize(text1)
        text2 = self.normalizer.normalize(text2)
        
        if text1 == text2:
            return page_diff
        
        lines1 = text1.splitlines() if text1 else []
        lines2 = text2.splitlines() if text2 else []
        
        lines1 = self.normalizer.normalize_lines(lines1)
        lines2 = self.normalizer.normalize_lines(lines2)
        
        diffs = self.comparer.compare_lines_advanced(lines1, lines2)
        
        for diff_type, content, line_num1, line_num2 in diffs:
            if diff_type == 'equal':
                continue
            
            if diff_type == 'insert':
                page_diff.additions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='addition',
                    content=content,
                    line_num=line_num2
                ))
            elif diff_type == 'delete':
                page_diff.deletions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='deletion',
                    content=content,
                    line_num=line_num1
                ))
        
        if page_diff.total_diffs == 0:
            page_diff = self._check_character_level_diff(text1, text2, page_num, page_diff)
        
        return page_diff
    
    def _check_character_level_diff(self, text1: str, text2: str, page_num: int, 
                                     page_diff: PageTextDiff) -> PageTextDiff:
        """
        字符级别的差异检测（当行级比较未检测到差异时使用）
        
        Args:
            text1: 第一个文本
            text2: 第二个文本
            page_num: 页码
            page_diff: 页面差异对象
            
        Returns:
            更新后的页面差异对象
        """
        norm1 = self.normalizer.normalize(text1, aggressive=True)
        norm2 = self.normalizer.normalize(text2, aggressive=True)
        
        if norm1 != norm2:
            char_diffs = self.comparer.compare_with_sequence_matcher(norm1, norm2)
            
            additions = []
            deletions = []
            
            for diff_type, content, start, end in char_diffs:
                if diff_type == 'insert' and content.strip():
                    additions.append(content)
                elif diff_type == 'delete' and content.strip():
                    deletions.append(content)
            
            for addition in additions:
                page_diff.additions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='addition',
                    content=f"[字符级差异] {addition}",
                    line_num=None
                ))
            
            for deletion in deletions:
                page_diff.deletions += 1
                page_diff.total_diffs += 1
                page_diff.diffs.append(TextDiff(
                    page_num=page_num,
                    diff_type='deletion',
                    content=f"[字符级差异] {deletion}",
                    line_num=None
                ))
        
        return page_diff
    
    def compare_pdfs(self, pdf1_path: str, pdf2_path: str) -> Tuple[List[PageTextDiff], dict]:
        """
        比较两个PDF文件的文本内容（增强版）
        
        Args:
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            
        Returns:
            包含页面差异列表和统计信息的元组
        """
        self.extractor1_name = 'none'
        self.extractor2_name = 'none'
        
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
            'total_diffs': 0,
            'extractor1': self.extractor1_name,
            'extractor2': self.extractor2_name,
            'text_quality1': self.text_quality1,
            'text_quality2': self.text_quality2,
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
        
        if stats['text_quality1'] < 0.2 or stats['text_quality2'] < 0.2:
            stats['low_text_quality_warning'] = True
            print("\n" + "!" * 60)
            print("警告: 检测到低质量的文本提取！")
            print(f"PDF 1 使用提取器: {stats['extractor1']}, 质量评分: {stats['text_quality1']:.2f}")
            print(f"PDF 2 使用提取器: {stats['extractor2']}, 质量评分: {stats['text_quality2']:.2f}")
            print("")
            print("可能的原因:")
            print("1. PDF是扫描版（图像格式），需要OCR才能提取文本")
            print("2. PDF中的文本被加密或使用了特殊字体")
            print("3. PDF排版非常复杂")
            print("")
            print("建议:")
            print("1. 使用视觉比较模式来检测差异")
            print("2. 如果是扫描版PDF，请先进行OCR处理")
            print("!" * 60 + "\n")
        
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
            '.warning { background: #fff3cd; color: #856404; padding: 10px; border: 1px solid #ffeeba; border-radius: 4px; margin: 10px 0; }',
            '</style>',
            '</head>',
            '<body>',
            '<h1>PDF文本差异报告</h1>',
            f'<p>比较文件: {pdf1_path} vs {pdf2_path}</p>'
        ]
        
        if self.text_quality1 < 0.2 or self.text_quality2 < 0.2:
            html_parts.append('<div class="warning">')
            html_parts.append('<strong>警告: 检测到低质量的文本提取！</strong><br>')
            html_parts.append(f'PDF 1 使用提取器: {self.extractor1_name}, 质量评分: {self.text_quality1:.2f}<br>')
            html_parts.append(f'PDF 2 使用提取器: {self.extractor2_name}, 质量评分: {self.text_quality2:.2f}<br>')
            html_parts.append('这可能是扫描版PDF或文本加密的PDF，建议使用视觉比较模式。')
            html_parts.append('</div>')
        
        max_pages = max(len(pdf1_pages), len(pdf2_pages))
        
        for i in range(max_pages):
            page_num = i + 1
            
            if i < len(pdf1_pages) and i < len(pdf2_pages):
                _, text1 = pdf1_pages[i]
                _, text2 = pdf2_pages[i]
                
                lines1 = text1.splitlines() if text1 else []
                lines2 = text2.splitlines() if text2 else []
                
                lines1 = self.normalizer.normalize_lines(lines1)
                lines2 = self.normalizer.normalize_lines(lines2)
                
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
