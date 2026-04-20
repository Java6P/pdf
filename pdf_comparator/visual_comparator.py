import os
import tempfile
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from pathlib import Path

try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


@dataclass
class VisualDiff:
    """视觉差异数据类"""
    page_num: int
    diff_percentage: float
    diff_regions: List[Tuple[int, int, int, int]] = field(default_factory=list)
    diff_image_path: Optional[str] = None
    has_diff: bool = False


class VisualComparator:
    """PDF视觉比较器"""
    
    def __init__(self, dpi: int = 150, threshold: float = 0.01):
        """
        初始化视觉比较器
        
        Args:
            dpi: 图像渲染精度（每英寸点数）
            threshold: 差异阈值，低于此值的差异将被忽略（百分比）
        """
        if not PDF2IMAGE_AVAILABLE:
            raise ImportError("pdf2image库未安装，请运行: pip install pdf2image")
        if not PIL_AVAILABLE:
            raise ImportError("Pillow库未安装，请运行: pip install Pillow")
        
        self.dpi = dpi
        self.threshold = threshold
        self.temp_dir = tempfile.mkdtemp()
    
    def pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
        """
        将PDF转换为图像列表
        
        Args:
            pdf_path: PDF文件路径
            
        Returns:
            PIL Image对象列表，每个元素对应一页
        """
        try:
            images = convert_from_path(
                pdf_path,
                dpi=self.dpi,
                fmt='png'
            )
            return images
        except Exception as e:
            raise Exception(f"PDF转图像失败: {str(e)}")
    
    def compare_images(self, img1: Image.Image, img2: Image.Image, page_num: int) -> VisualDiff:
        """
        比较两个图像
        
        Args:
            img1: 第一个图像
            img2: 第二个图像
            page_num: 页码
            
        Returns:
            VisualDiff对象，包含差异信息
        """
        visual_diff = VisualDiff(page_num=page_num, diff_percentage=0.0, has_diff=False)
        
        if img1.size != img2.size:
            new_size = (
                max(img1.size[0], img2.size[0]),
                max(img1.size[1], img2.size[1])
            )
            img1_padded = Image.new('RGB', new_size, (255, 255, 255))
            img2_padded = Image.new('RGB', new_size, (255, 255, 255))
            img1_padded.paste(img1, (0, 0))
            img2_padded.paste(img2, (0, 0))
            img1 = img1_padded
            img2 = img2_padded
        
        if img1.mode != 'RGB':
            img1 = img1.convert('RGB')
        if img2.mode != 'RGB':
            img2 = img2.convert('RGB')
        
        diff = ImageChops.difference(img1, img2)
        
        if diff.getbbox() is None:
            return visual_diff
        
        diff_gray = diff.convert('L')
        
        total_pixels = img1.size[0] * img1.size[1]
        diff_pixels = sum(diff_gray.histogram()[1:])
        
        diff_percentage = (diff_pixels / total_pixels) * 100
        
        if diff_percentage <= self.threshold:
            return visual_diff
        
        visual_diff.diff_percentage = diff_percentage
        visual_diff.has_diff = True
        
        diff_regions = self._find_diff_regions(diff_gray)
        visual_diff.diff_regions = diff_regions
        
        diff_image = self._create_diff_visualization(img1, img2, diff, diff_regions)
        diff_image_path = os.path.join(self.temp_dir, f'diff_page_{page_num}.png')
        diff_image.save(diff_image_path)
        visual_diff.diff_image_path = diff_image_path
        
        return visual_diff
    
    def _find_diff_regions(self, diff_gray: Image.Image, min_region_size: int = 100) -> List[Tuple[int, int, int, int]]:
        """
        查找差异区域
        
        Args:
            diff_gray: 灰度差异图像
            min_region_size: 最小区域大小（像素）
            
        Returns:
            差异区域列表，每个区域是(left, top, right, bottom)格式
        """
        regions = []
        threshold_value = 30
        
        binary = diff_gray.point(lambda x: 255 if x > threshold_value else 0, '1')
        
        visited = set()
        width, height = binary.size
        
        for y in range(height):
            for x in range(width):
                if (x, y) not in visited and binary.getpixel((x, y)):
                    region = self._flood_fill(binary, x, y, visited)
                    if len(region) >= min_region_size:
                        min_x = min(p[0] for p in region)
                        max_x = max(p[0] for p in region)
                        min_y = min(p[1] for p in region)
                        max_y = max(p[1] for p in region)
                        
                        padding = 10
                        min_x = max(0, min_x - padding)
                        min_y = max(0, min_y - padding)
                        max_x = min(width - 1, max_x + padding)
                        max_y = min(height - 1, max_y + padding)
                        
                        regions.append((min_x, min_y, max_x, max_y))
        
        return regions
    
    def _flood_fill(self, binary: Image.Image, start_x: int, start_y: int, 
                    visited: set) -> List[Tuple[int, int]]:
        """
        洪水填充算法查找连通区域
        
        Args:
            binary: 二值图像
            start_x: 起始X坐标
            start_y: 起始Y坐标
            visited: 已访问像素集合
            
        Returns:
            连通区域的像素列表
        """
        region = []
        stack = [(start_x, start_y)]
        width, height = binary.size
        
        while stack:
            x, y = stack.pop()
            if (x, y) in visited:
                continue
            if x < 0 or x >= width or y < 0 or y >= height:
                continue
            if not binary.getpixel((x, y)):
                continue
            
            visited.add((x, y))
            region.append((x, y))
            
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                stack.append((x + dx, y + dy))
        
        return region
    
    def _create_diff_visualization(self, img1: Image.Image, img2: Image.Image, 
                                    diff: Image.Image, regions: List[Tuple[int, int, int, int]]) -> Image.Image:
        """
        创建差异可视化图像
        
        Args:
            img1: 第一个图像
            img2: 第二个图像
            diff: 差异图像
            regions: 差异区域
            
        Returns:
            可视化差异图像
        """
        width = img1.size[0] * 2 + 50
        height = max(img1.size[1], img2.size[1]) + 80
        
        result = Image.new('RGB', (width, height), (255, 255, 255))
        draw = ImageDraw.Draw(result)
        
        try:
            font = ImageFont.truetype("arial.ttf", 24)
            small_font = ImageFont.truetype("arial.ttf", 16)
        except:
            font = ImageFont.load_default()
            small_font = ImageFont.load_default()
        
        draw.text((10, 10), "PDF 1", fill=(0, 0, 0), font=font)
        draw.text((img1.size[0] + 60, 10), "PDF 2", fill=(0, 0, 0), font=font)
        
        result.paste(img1, (10, 50))
        result.paste(img2, (img1.size[0] + 60, 50))
        
        for region in regions:
            x1, y1, x2, y2 = region
            
            draw.rectangle(
                [x1 + 10, y1 + 50, x2 + 10, y2 + 50],
                outline=(255, 0, 0),
                width=3
            )
            
            draw.rectangle(
                [x1 + img1.size[0] + 60, y1 + 50, x2 + img1.size[0] + 60, y2 + 50],
                outline=(255, 0, 0),
                width=3
            )
        
        diff_overlay = diff.convert('RGBA')
        data = diff_overlay.getdata()
        new_data = []
        for item in data:
            if item[0] == 0 and item[1] == 0 and item[2] == 0:
                new_data.append((0, 0, 0, 0))
            else:
                new_data.append((255, 0, 0, 128))
        diff_overlay.putdata(new_data)
        
        combined = Image.new('RGBA', img1.size, (255, 255, 255, 0))
        combined.paste(img1.convert('RGBA'), (0, 0))
        combined.paste(diff_overlay, (0, 0), mask=diff_overlay)
        
        legend_x = width // 2 - 100
        legend_y = height - 40
        draw.rectangle([legend_x, legend_y, legend_x + 20, legend_y + 20], fill=(255, 0, 0), outline=(0, 0, 0))
        draw.text((legend_x + 30, legend_y), "差异区域", fill=(0, 0, 0), font=small_font)
        
        return result
    
    def compare_pdfs(self, pdf1_path: str, pdf2_path: str) -> Tuple[List[VisualDiff], dict]:
        """
        比较两个PDF文件的视觉内容
        
        Args:
            pdf1_path: 第一个PDF文件路径
            pdf2_path: 第二个PDF文件路径
            
        Returns:
            包含视觉差异列表和统计信息的元组
        """
        img1_list = self.pdf_to_images(pdf1_path)
        img2_list = self.pdf_to_images(pdf2_path)
        
        all_diffs = []
        stats = {
            'total_pages_pdf1': len(img1_list),
            'total_pages_pdf2': len(img2_list),
            'pages_with_diffs': 0,
            'total_diff_percentage': 0.0,
            'avg_diff_percentage': 0.0
        }
        
        max_pages = max(len(img1_list), len(img2_list))
        
        for i in range(max_pages):
            page_num = i + 1
            
            if i < len(img1_list) and i < len(img2_list):
                visual_diff = self.compare_images(img1_list[i], img2_list[i], page_num)
            elif i < len(img1_list):
                visual_diff = VisualDiff(
                    page_num=page_num,
                    diff_percentage=100.0,
                    has_diff=True,
                    diff_regions=[],
                    diff_image_path=None
                )
            else:
                visual_diff = VisualDiff(
                    page_num=page_num,
                    diff_percentage=100.0,
                    has_diff=True,
                    diff_regions=[],
                    diff_image_path=None
                )
            
            if visual_diff.has_diff:
                stats['pages_with_diffs'] += 1
                stats['total_diff_percentage'] += visual_diff.diff_percentage
            
            all_diffs.append(visual_diff)
        
        if stats['pages_with_diffs'] > 0:
            stats['avg_diff_percentage'] = stats['total_diff_percentage'] / stats['pages_with_diffs']
        
        return all_diffs, stats
    
    def cleanup(self):
        """清理临时文件"""
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
