#!/usr/bin/env python3
"""
PDF文件比较工具 - 命令行版本
支持文本比较和视觉比较两种方式
"""

import argparse
import sys
import os
from pathlib import Path
from datetime import datetime

from pdf_comparator import TextComparator, VisualComparator, DiffGenerator


def print_banner():
    """打印横幅"""
    banner = """
╔═══════════════════════════════════════════════════════════╗
║                    PDF 文件比较工具                          ║
║                    PDF Comparison Tool                       ║
╚═══════════════════════════════════════════════════════════╝
"""
    print(banner)


def print_separator(char="═", length=60):
    """打印分隔线"""
    print(char * length)


def print_text_diffs(text_diffs, text_stats):
    """打印文本差异"""
    print_separator()
    print("【文本比较结果】")
    print_separator()
    
    print(f"\nPDF 1 页数: {text_stats['total_pages_pdf1']}")
    print(f"PDF 2 页数: {text_stats['total_pages_pdf2']}")
    print(f"有差异的页数: {text_stats['pages_with_diffs']}")
    print(f"差异总数: {text_stats['total_diffs']}")
    print(f"  - 新增行数: {text_stats['total_additions']}")
    print(f"  - 删除行数: {text_stats['total_deletions']}\n")
    
    if text_stats['total_diffs'] == 0:
        print("✓ 未发现文本差异")
        return
    
    print("差异详情:")
    print_separator("-")
    
    for page_diff in text_diffs:
        if page_diff.total_diffs == 0:
            continue
        
        print(f"\n第 {page_diff.page_num} 页 - 差异数: {page_diff.total_diffs}")
        print(f"  新增: {page_diff.additions} 行, 删除: {page_diff.deletions} 行")
        print("  " + "-" * 40)
        
        for diff in page_diff.diffs:
            line_num = diff.line_num or "N/A"
            
            if diff.diff_type == 'addition':
                prefix = f"+ [行 {line_num:>3}] "
                color_code = "\033[92m"
            elif diff.diff_type == 'deletion':
                prefix = f"- [行 {line_num:>3}] "
                color_code = "\033[91m"
            else:
                prefix = f"  [行 {line_num:>3}] "
                color_code = "\033[0m"
            
            if sys.stdout.isatty():
                print(f"  {color_code}{prefix}{diff.content}\033[0m")
            else:
                print(f"  {prefix}{diff.content}")


def print_visual_diffs(visual_diffs, visual_stats):
    """打印视觉差异"""
    print_separator()
    print("【视觉比较结果】")
    print_separator()
    
    if not visual_diffs:
        print("\n未进行视觉比较")
        return
    
    print(f"\n有视觉差异的页数: {visual_stats['pages_with_diffs']}")
    print(f"平均差异百分比: {visual_stats['avg_diff_percentage']:.2f}%\n")
    
    has_diff = any(v.has_diff for v in visual_diffs)
    
    if not has_diff:
        print("✓ 未发现视觉差异")
        return
    
    print("差异详情:")
    print_separator("-")
    
    for visual_diff in visual_diffs:
        if not visual_diff.has_diff:
            continue
        
        print(f"\n第 {visual_diff.page_num} 页:")
        print(f"  差异百分比: {visual_diff.diff_percentage:.2f}%")
        if visual_diff.diff_regions:
            print(f"  检测到 {len(visual_diff.diff_regions)} 个差异区域")
        if visual_diff.diff_image_path:
            print(f"  差异图像: {visual_diff.diff_image_path}")


def compare_pdfs(pdf1_path, pdf2_path, compare_type='text', output_path=None, verbose=False):
    """
    比较PDF文件
    
    Args:
        pdf1_path: 第一个PDF文件路径
        pdf2_path: 第二个PDF文件路径
        compare_type: 比较类型 ('text', 'visual', 'both')
        output_path: 输出PDF文件路径（可选）
        verbose: 是否显示详细信息
    """
    text_diffs = []
    text_stats = {'total_diffs': 0, 'pages_with_diffs': 0, 
                  'total_pages_pdf1': 0, 'total_pages_pdf2': 0,
                  'total_additions': 0, 'total_deletions': 0, 'total_modifications': 0}
    
    visual_diffs = []
    visual_stats = {}
    visual_comparator = None
    
    try:
        if compare_type in ['text', 'both']:
            if verbose:
                print("\n正在提取文本并进行比较...")
            
            text_comparator = TextComparator()
            text_diffs, text_stats = text_comparator.compare_pdfs(pdf1_path, pdf2_path)
            
            if verbose or output_path is None:
                print_text_diffs(text_diffs, text_stats)
        
        if compare_type in ['visual', 'both']:
            if verbose:
                print("\n正在进行视觉比较...")
            
            visual_comparator = VisualComparator(dpi=150, threshold=0.01)
            visual_diffs, visual_stats = visual_comparator.compare_pdfs(pdf1_path, pdf2_path)
            
            if verbose or output_path is None:
                print_visual_diffs(visual_diffs, visual_stats)
        
        if output_path:
            if verbose:
                print(f"\n正在生成差异报告: {output_path}")
            
            diff_generator = DiffGenerator()
            
            include_visual = compare_type in ['visual', 'both']
            diff_generator.generate_diff_pdf(
                output_path=output_path,
                pdf1_path=pdf1_path,
                pdf2_path=pdf2_path,
                text_diffs=text_diffs,
                text_stats=text_stats,
                visual_diffs=visual_diffs if include_visual else None,
                visual_stats=visual_stats if include_visual else None,
                include_visual=include_visual
            )
            
            print(f"\n✓ 差异报告已保存到: {output_path}")
        
        if verbose:
            print_separator()
            print("比较完成!")
        
        return {
            'text_diffs': text_diffs,
            'text_stats': text_stats,
            'visual_diffs': visual_diffs,
            'visual_stats': visual_stats
        }
        
    except Exception as e:
        print(f"\n✗ 错误: {str(e)}")
        import traceback
        if verbose:
            traceback.print_exc()
        sys.exit(1)
    finally:
        if visual_comparator:
            visual_comparator.cleanup()


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='PDF文件比较工具 - 支持文本比较和视觉比较',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  # 仅文本比较（在控制台显示）
  python pdf_diff_tool.py file1.pdf file2.pdf
  
  # 文本+视觉比较（在控制台显示）
  python pdf_diff_tool.py file1.pdf file2.pdf --type both
  
  # 仅视觉比较，输出到PDF文件
  python pdf_diff_tool.py file1.pdf file2.pdf --type visual --output diff_report.pdf
  
  # 详细模式
  python pdf_diff_tool.py file1.pdf file2.pdf --verbose
        '''
    )
    
    parser.add_argument('pdf1', help='第一个PDF文件路径')
    parser.add_argument('pdf2', help='第二个PDF文件路径')
    
    parser.add_argument(
        '--type', '-t',
        choices=['text', 'visual', 'both'],
        default='text',
        help='比较类型: text(仅文本), visual(仅视觉), both(两者) (默认: text)'
    )
    
    parser.add_argument(
        '--output', '-o',
        help='输出差异报告的PDF文件路径（如果不指定，则在控制台显示结果）'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='显示详细信息'
    )
    
    parser.add_argument(
        '--gui', '-g',
        action='store_true',
        help='启动图形化界面'
    )
    
    args = parser.parse_args()
    
    if args.gui:
        from pdf_comparator_gui import main as gui_main
        gui_main()
        return
    
    print_banner()
    
    pdf1_path = Path(args.pdf1)
    pdf2_path = Path(args.pdf2)
    
    if not pdf1_path.exists():
        print(f"✗ 错误: 文件不存在: {pdf1_path}")
        sys.exit(1)
    
    if not pdf2_path.exists():
        print(f"✗ 错误: 文件不存在: {pdf2_path}")
        sys.exit(1)
    
    if args.verbose:
        print(f"比较文件:")
        print(f"  PDF 1: {pdf1_path}")
        print(f"  PDF 2: {pdf2_path}")
        print(f"比较类型: {args.type}")
        if args.output:
            print(f"输出文件: {args.output}")
        print(f"比较时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    compare_pdfs(
        pdf1_path=str(pdf1_path),
        pdf2_path=str(pdf2_path),
        compare_type=args.type,
        output_path=args.output,
        verbose=args.verbose
    )


if __name__ == "__main__":
    main()
