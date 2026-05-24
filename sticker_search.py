from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import re
import ssl
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence


COMMON_AUDIO_EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".aiff", ".aif"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"}
DEFAULT_WEB_OUTPUT_DIR = "grabbed_stickers"
FABIAOQING_BASE_URL = "http://fabiaoqing.com/"
SOOGIF_BASE_URL = "https://www.soogif.com/"
QUDOUTU_BASE_URL = "https://www.qudoutu.cn/"
DIYDOUTU_BASE_URL = "https://www.diydoutu.com/"
MAX_HOT_FETCH_ROUNDS = 24
HOT_UI_MAX_COUNT = 1000
HOT_SOURCE_LABELS = {
	"rotate": "混合模式",
	"fabiaoqing": "发表情",
	"soogif": "SOOGIF",
	"qudoutu": "去斗图",
	"diydoutu": "DIY斗图",
}
LEGACY_SOURCE_MODE_ALIASES = {
	"fabiaoqing-hot": "fabiaoqing",
	"fabiaoqing-random": "fabiaoqing",
	"fabiaoqing-pool": "fabiaoqing",
	"soogif-hot": "soogif",
	"qudoutu-hot": "qudoutu",
}
SITE_STAGE_SEQUENCE = ("hot", "abstract", "funny", "series")
SITE_STAGE_LABELS = {
	"hot": "热门",
	"abstract": "抽象",
	"funny": "搞怪",
	"series": "系列",
}
FABIAOQING_CATEGORY_TYPES = (
	("hot", "发表情分类-当下流行"),
	("qunliao", "发表情分类-群聊"),
	("doutu", "发表情分类-斗图模式"),
	("duiren", "发表情分类-怼人"),
	("emoji", "发表情分类-emoji"),
	("liaomei", "发表情分类-情侣表情包"),
)
SOOGIF_HOT_KEYWORDS = (
	"无语",
	"鄙视",
	"鼓掌",
	"开心",
	"流泪",
	"惊讶",
	"猫猫",
	"狗狗",
	"困",
	"挑衅",
	"委屈",
	"生气",
	"吃瓜",
	"问号",
	"震惊",
	"白眼",
	"摸鱼",
	"狗头",
	"熊猫头",
	"蘑菇头",
	"赞",
	"拒绝",
	"拜托",
	"尴尬",
	"哭哭",
	"傻眼",
	"加油",
	"期待",
	"打工",
	"社死",
	"发疯",
	"沉默",
)
QUDOUTU_SECTION_PATHS = (
	("hot", "去斗图-热门"),
	("doutu", "去斗图-斗图"),
	("gif", "去斗图-GIF动图"),
	("miao", "去斗图-喵星人"),
	("wang", "去斗图-汪星人"),
	("xiongmaotou", "去斗图-熊猫头"),
	("xilie", "去斗图-系列"),
)
SOOGIF_STAGE_SECTIONS = {
	"hot": ("sort/147", "SOOGIF-热门"),
	"abstract": ("sort/124", "SOOGIF-抽象"),
	"funny": ("sort/154", "SOOGIF-搞怪"),
	"series": ("sort/124", "SOOGIF-系列"),
}
QUDOUTU_STAGE_SECTIONS = {
	"hot": ("hot", "去斗图-热门"),
	"abstract": ("xiongmaotou", "去斗图-抽象"),
	"funny": ("doutu", "去斗图-搞怪"),
	"series": ("xilie", "去斗图-系列"),
}
DIYDOUTU_STAGE_TAGS = {
	"hot": ("latest-bqb", "DIY斗图-热门"),
	"abstract": ("熊猫头", "DIY斗图-抽象"),
	"funny": ("搞笑", "DIY斗图-搞怪"),
	"series": ("latest-bqb", "DIY斗图-系列"),
}
TOKEN_SPLIT_PATTERN = re.compile(r"[^0-9A-Za-z\u4e00-\u9fff]+")
SYNONYM_MAP = {
	"开心": {"高兴", "快乐", "笑", "哈哈", "乐"},
	"高兴": {"开心", "快乐", "笑", "哈哈", "乐"},
	"难过": {"伤心", "委屈", "哭", "悲伤", "emo"},
	"伤心": {"难过", "委屈", "哭", "悲伤", "emo"},
	"生气": {"愤怒", "怒", "火大", "气死", "炸毛"},
	"愤怒": {"生气", "怒", "火大", "气死", "炸毛"},
	"无语": {"汗", "尴尬", "服了", "沉默", "白眼"},
	"尴尬": {"无语", "汗", "社死", "僵住"},
	"惊讶": {"震惊", "吃惊", "卧槽", "天啊"},
	"哭": {"难过", "伤心", "泪", "泣"},
	"可爱": {"萌", "cute", "软萌", "撒娇"},
	"dog": {"puppy", "柴犬", "狗", "小狗"},
	"cat": {"kitten", "猫", "小猫", "喵"},
	"happy": {"joy", "smile", "funny", "开心", "高兴"},
	"sad": {"cry", "down", "难过", "伤心"},
	"angry": {"mad", "rage", "生气", "愤怒"},
	"awkward": {"embarrassed", "cringe", "尴尬", "无语"},
}
CANONICAL_KEYWORD_RULES: dict[str, tuple[str, ...]] = {
	"开心": ("开心", "高兴", "快乐", "笑死我了", "笑疯了", "太爽了", "下班啦", "好耶", "芜湖"),
	"无语": ("无语", "无了个大语", "这也行", "服了", "真服了", "离谱", "好家伙"),
	"尴尬": ("尴尬", "社死", "汗流浃背", "脚趾抠地", "僵住了"),
	"生气": ("生气", "愤怒", "气死了", "火大", "炸毛", "别惹我"),
	"难过": ("难过", "伤心", "委屈", "破防了", "破防", "emo", "想哭", "泪目"),
	"惊讶": ("惊讶", "震惊", "卧槽", "天啊", "真的假的", "不敢相信"),
	"谢谢": ("谢谢", "感谢", "谢谢老板", "老板大气", "太给力了"),
	"可爱": ("可爱", "萌", "太可爱了", "软萌", "小可爱"),
}


@dataclass
class TranscriptSegment:
	start: float
	end: float
	text: str


@dataclass
class RemoteStickerItem:
	title: str
	detail_url: str
	image_url: str
	tags: list[str] = field(default_factory=list)
	source_site: str = "fabiaoqing"


@dataclass
class SegmentResult:
	index: int
	text: str
	provider_query: str
	segment_dir: str
	source_name: str = ""
	total_count: int = 0
	stickers: list[dict[str, object]] = field(default_factory=list)


@dataclass
class StoryBeat:
	index: int
	stage: str
	text: str
	emotion: str
	query: str


def build_parser() -> argparse.ArgumentParser:
	parser = argparse.ArgumentParser(description="Grab remote stickers from text or audio and store them locally in segment order.")
	subparsers = parser.add_subparsers(dest="command", required=True)

	search_parser = subparsers.add_parser("search-web", help="Grab remote stickers from segmented text or audio.")
	search_parser.add_argument("--text", help="Input text. Multiple lines are treated as multiple ordered segments.")
	search_parser.add_argument("--text-file", help="Optional text file. Each non-empty line becomes one segment.")
	search_parser.add_argument("--audio", help="Audio file to transcribe into ordered segments.")
	search_parser.add_argument("--language", choices=["auto", "zh", "en"], default="auto", help="Audio language hint.")
	search_parser.add_argument("--model-size", default="small", help="Whisper model size used for audio queries.")
	search_parser.add_argument("--beam-size", type=int, default=5, help="Whisper beam size used for audio queries.")
	search_parser.add_argument("--top-k", type=int, default=4, help="Downloaded stickers per segment.")
	search_parser.add_argument("--output-dir", default=DEFAULT_WEB_OUTPUT_DIR, help="Directory for ordered sticker downloads.")

	story_parser = subparsers.add_parser("story-preview", help="Preview meme-story beats from text or audio.")
	story_parser.add_argument("--text", help="Input text. Multiple lines are treated as multiple ordered segments.")
	story_parser.add_argument("--text-file", help="Optional text file. Each non-empty line becomes one segment.")
	story_parser.add_argument("--audio", help="Audio file to transcribe into ordered segments.")
	story_parser.add_argument("--language", choices=["auto", "zh", "en"], default="auto", help="Audio language hint.")
	story_parser.add_argument("--model-size", default="small", help="Whisper model size used for audio queries.")
	story_parser.add_argument("--beam-size", type=int, default=5, help="Whisper beam size used for audio queries.")

	hot_parser = subparsers.add_parser("grab-hot", help="Grab hot stickers from the provider.")
	hot_parser.add_argument("--count", type=int, default=10, help="Number of hot stickers to download this run.")
	hot_parser.add_argument(
		"--source-mode",
		choices=["rotate", "fabiaoqing", "soogif", "qudoutu", "diydoutu", "fabiaoqing-hot", "fabiaoqing-random", "fabiaoqing-pool", "soogif-hot", "qudoutu-hot"],
		default="rotate",
		help="Hot source mode. rotate mixes websites in hot, abstract, funny, series order.",
	)
	hot_parser.add_argument("--output-dir", default=DEFAULT_WEB_OUTPUT_DIR, help="Directory to store hot sticker downloads.")

	download_parser = subparsers.add_parser("download", help="Download sticker assets from a JSON or CSV manifest.")
	download_parser.add_argument("--metadata", required=True, help="JSON or CSV manifest containing remote urls.")
	download_parser.add_argument("--output-dir", default=DEFAULT_WEB_OUTPUT_DIR, help="Directory to store downloaded stickers.")
	download_parser.add_argument("--limit", type=int, default=0, help="Max number of rows to download. 0 means no limit.")

	return parser


def main() -> int:
	args = build_parser().parse_args()
	if args.command == "search-web":
		return run_web_search(args)
	if args.command == "story-preview":
		return run_story_preview(args)
	if args.command == "grab-hot":
		return run_grab_hot(args)
	if args.command == "download":
		return run_download(args)
	raise SystemExit(f"Unsupported command: {args.command}")


def run_web_search(args: argparse.Namespace) -> int:
	segments = prepare_input_segments(
		text=args.text,
		text_file=args.text_file,
		audio_path=args.audio,
		language_hint=args.language,
		model_size=args.model_size,
		beam_size=args.beam_size,
	)
	output_dir = Path(args.output_dir).expanduser().resolve()
	results = process_segments_to_local(segments, output_dir=output_dir, top_k=args.top_k)
	print(f"Segments: {len(results)}")
	print(f"Output directory: {output_dir}")
	return 0


def run_story_preview(args: argparse.Namespace) -> int:
	segments = prepare_story_input_segments(
		text=args.text,
		text_file=args.text_file,
		audio_path=args.audio,
		language_hint=args.language,
		model_size=args.model_size,
		beam_size=args.beam_size,
	)
	beats = build_story_preview(segments)
	for beat in beats:
		print(f"{beat.index}. [{beat.stage}] {beat.emotion} -> {beat.query} :: {beat.text}")
	return 0


def prepare_story_input_segments(
	text: str | None,
	text_file: str | None,
	audio_path: str | None,
	language_hint: str,
	model_size: str,
	beam_size: int,
) -> list[str]:
	if audio_path:
		audio_file = Path(audio_path).expanduser().resolve()
		validate_audio_path(audio_file)
		transcript_segments, _ = transcribe_audio(audio_file, language_hint, model_size, beam_size)
		return [clean_text(segment.text) for segment in transcript_segments if clean_text(segment.text)]
	combined_text = collect_story_text_input(text=text, text_file=text_file)
	segments = split_story_input_into_segments(combined_text)
	if not segments:
		raise SystemExit("Provide text, text file, or audio input.")
	return segments


def collect_story_text_input(text: str | None, text_file: str | None) -> str:
	parts: list[str] = []
	if text:
		parts.append(text)
	if text_file:
		path = Path(text_file).expanduser().resolve()
		if not path.exists():
			raise SystemExit(f"Text file does not exist: {path}")
		parts.append(path.read_text(encoding="utf-8"))
	return clean_text("\n".join(parts), collapse_newlines=False)


def split_story_input_into_segments(text: str) -> list[str]:
	lines = [clean_text(line) for line in text.splitlines() if clean_text(line)]
	if lines:
		return lines
	content = clean_text(text)
	if not content:
		return []
	return [content]


def run_download(args: argparse.Namespace) -> int:
	items = load_metadata_entries(args.metadata)
	if args.limit and args.limit > 0:
		items = items[: args.limit]
	output_dir = Path(args.output_dir).expanduser().resolve()
	output_dir.mkdir(parents=True, exist_ok=True)
	downloaded = download_stickers(items, output_dir)
	if not downloaded:
		raise SystemExit("No sticker was downloaded. Check whether metadata contains valid urls.")
	print(f"Downloaded stickers: {len(downloaded)}")
	print(f"Output directory: {output_dir}")
	return 0


def run_grab_hot(args: argparse.Namespace) -> int:
	output_dir = Path(args.output_dir).expanduser().resolve()
	results = grab_hot_stickers(output_dir=output_dir, count=args.count, source_mode=normalize_hot_source_mode(args.source_mode))
	print(f"Downloaded stickers: {sum(len(result.stickers) for result in results)}")
	print(f"Output directory: {output_dir}")
	return 0


def prepare_input_segments(
	text: str | None,
	text_file: str | None,
	audio_path: str | None,
	language_hint: str,
	model_size: str,
	beam_size: int,
) -> list[str]:
	if audio_path:
		audio_file = Path(audio_path).expanduser().resolve()
		validate_audio_path(audio_file)
		transcript_segments, _ = transcribe_audio(audio_file, language_hint, model_size, beam_size)
		return segment_texts_from_transcript(transcript_segments)
	combined_text = collect_text_input(text=text, text_file=text_file)
	segments = split_text_into_segments(combined_text)
	if not segments:
		raise SystemExit("Provide text, text file, or audio input.")
	return segments


def preview_segment_queries(
	text: str | None,
	text_file: str | None,
	audio_path: str | None,
	language_hint: str,
	model_size: str,
	beam_size: int,
) -> list[tuple[str, str]]:
	segments = prepare_input_segments(
		text=text,
		text_file=text_file,
		audio_path=audio_path,
		language_hint=language_hint,
		model_size=model_size,
		beam_size=beam_size,
	)
	return [(segment, build_web_keyword_query(segment)) for segment in segments]


def build_story_preview(segments: Sequence[str]) -> list[StoryBeat]:
	beats: list[StoryBeat] = []
	for segment_text in segments:
		beats.extend(plan_story_beats_for_segment(segment_text, start_index=len(beats) + 1))
	return beats


def plan_story_beats_for_segment(text: str, start_index: int = 1) -> list[StoryBeat]:
	cleaned = clean_text(text)
	parts = split_story_text_into_parts(cleaned)
	if len(parts) <= 1:
		parts = synthesize_story_parts(normalize_copy_text(cleaned))
	style_hint = detect_story_style_hint(cleaned)
	beats: list[StoryBeat] = []
	for offset, part in enumerate(parts):
		stage = story_stage_name(offset, len(parts))
		emotion = detect_story_emotion(part, fallback_stage=stage)
		query = build_story_query(part, emotion=emotion, style_hint=style_hint)
		beats.append(StoryBeat(index=start_index + offset, stage=stage, text=part, emotion=emotion, query=query))
	return beats


def split_story_text_into_parts(text: str) -> list[str]:
	parts = [clean_text(part) for part in re.split(r"[。！？!?；;，,、]+", text) if clean_text(part)]
	if len(parts) > 1:
		return parts[:8]
	parts = [clean_text(part) for part in re.split(r"(但是|然后|结果|后来|突然|最后|所以|于是)", text) if clean_text(part)]
	merged: list[str] = []
	current = ""
	for part in parts:
		if part in {"但是", "然后", "结果", "后来", "突然", "最后", "所以", "于是"}:
			if current:
				merged.append(clean_text(current))
			current = part
		else:
			current = f"{current}{part}"
	if current:
		merged.append(clean_text(current))
	return merged[:8]


def synthesize_story_parts(text: str) -> list[str]:
	base = clean_text(text)
	return [
		f"先开个场 {base}",
		f"看到这件事之后的第一反应 {base}",
		f"情绪开始升级 {base}",
		f"最后收尾 {base}",
	]


def story_stage_name(index: int, total: int) -> str:
	if total <= 1:
		return "单段"
	if index == 0:
		return "开场"
	if index == total - 1:
		return "收尾"
	if index == total - 2 and total >= 4:
		return "反转"
	return "推进"


def detect_story_emotion(text: str, fallback_stage: str) -> str:
	normalized = normalize_copy_text(text).lower()
	rules = [
		("开心", ("开心", "高兴", "好耶", "爽", "哈哈", "笑", "赢了", "喜欢")),
		("难过", ("难过", "伤心", "哭", "委屈", "破防", "emo")),
		("生气", ("生气", "气", "愤怒", "火大", "骂", "无语死了")),
		("无语", ("无语", "服了", "离谱", "白眼", "沉默", "问号")),
		("惊讶", ("惊讶", "震惊", "卧槽", "天啊", "突然", "居然")),
		("可爱", ("可爱", "猫", "狗", "萌", "宝宝", "亲亲")),
	]
	for emotion, aliases in rules:
		if any(alias.lower() in normalized for alias in aliases):
			return emotion
	stage_defaults = {
		"开场": "试探",
		"推进": "反应",
		"反转": "无语",
		"收尾": "摆烂",
		"单段": "反应",
	}
	return stage_defaults.get(fallback_stage, "反应")


def detect_story_style_hint(text: str) -> str:
	normalized = normalize_copy_text(text).lower()
	style_rules = [
		("熊猫头", ("熊猫头", "熊猫")),
		("猫猫", ("猫猫", "猫咪", "小猫", "喵")),
		("狗狗", ("狗狗", "小狗", "柴犬", "狗头")),
		("蘑菇头", ("蘑菇头",)),
	]
	for style, aliases in style_rules:
		if any(alias.lower() in normalized for alias in aliases):
			return style
	return "表情包"


def build_story_query(text: str, emotion: str, style_hint: str) -> str:
	base_query = build_web_keyword_query(text)
	parts = [style_hint, emotion, base_query]
	unique_parts: list[str] = []
	for part in parts:
		if part and part not in unique_parts:
			unique_parts.append(part)
	return " ".join(unique_parts[:3])


def process_segments_to_local(segments: Sequence[str], output_dir: Path, top_k: int) -> list[SegmentResult]:
	output_dir.mkdir(parents=True, exist_ok=True)
	results: list[SegmentResult] = []
	for index, segment_text in enumerate(segments, start=1):
		provider_query = build_web_keyword_query(segment_text)
		segment_dir = output_dir / build_folder_name(provider_query)
		segment_dir.mkdir(parents=True, exist_ok=True)
		remote_items = search_fabiaoqing(provider_query, top_k)
		manifest_items = [
			{
				"title": item.title,
				"tags": item.tags,
				"url": item.image_url,
				"detail_url": item.detail_url,
				"source_site": item.source_site,
			}
			for item in remote_items
		]
		downloaded = download_stickers(manifest_items, segment_dir)
		results.append(
			SegmentResult(
				index=index,
				text=segment_text,
				provider_query=provider_query,
				segment_dir=str(segment_dir),
				source_name="搜索抓取",
				total_count=count_image_files(segment_dir),
				stickers=downloaded,
			)
		)
	return results


def grab_hot_stickers(output_dir: Path, count: int, source_mode: str = "rotate") -> list[SegmentResult]:
	source_mode = normalize_hot_source_mode(source_mode)
	hot_dir = output_dir / "热门"
	hot_dir.mkdir(parents=True, exist_ok=True)
	results_by_source: dict[str, SegmentResult] = {}
	source_order: list[str] = []
	total_new = 0
	stalled_rounds = 0
	for attempt in range(MAX_HOT_FETCH_ROUNDS):
		if total_new >= count:
			break
		plan = build_hot_source_plan(
			source_mode=source_mode,
			existing_count=count_image_files(hot_dir),
			attempt=attempt,
			allow_category_fallback=source_mode in {"rotate", "fabiaoqing"} and attempt >= 3,
		)
		if not plan:
			break
		round_added = 0
		for source_name, items in plan:
			remaining = count - total_new
			if remaining <= 0:
				break
			if source_name not in results_by_source:
				source_order.append(source_name)
				results_by_source[source_name] = SegmentResult(
					index=len(source_order),
					text="热门表情包",
					provider_query="热门",
					segment_dir=str(hot_dir),
					source_name=source_name,
					total_count=count_image_files(hot_dir),
					stickers=[],
				)
			if source_mode == "rotate":
				remaining_slots = len(plan)
				target_new = max(1, (remaining + remaining_slots - 1) // remaining_slots)
			else:
				target_new = remaining
			downloaded = download_stickers(items, hot_dir, max_new=target_new)
			if downloaded:
				results_by_source[source_name].stickers.extend(downloaded)
				round_added += len(downloaded)
				total_new += len(downloaded)
		current_total = count_image_files(hot_dir)
		for source_name in source_order:
			results_by_source[source_name].total_count = current_total
		if round_added == 0:
			stalled_rounds += 1
			if stalled_rounds >= 3:
				break
		else:
			stalled_rounds = 0
	results = [results_by_source[source_name] for source_name in source_order]
	if not results:
		results.append(
			SegmentResult(index=1, text="热门表情包", provider_query="热门", segment_dir=str(hot_dir), source_name=HOT_SOURCE_LABELS.get(source_mode, source_mode), total_count=count_image_files(hot_dir), stickers=[])
		)
	return results


def build_hot_source_plan(source_mode: str, existing_count: int, attempt: int = 0, allow_category_fallback: bool = False) -> list[tuple[str, list[dict[str, object]]]]:
	source_mode = normalize_hot_source_mode(source_mode)
	stage = current_stage_for_attempt(attempt)
	stage_attempt = attempt % 3
	if source_mode == "rotate":
		return build_mixed_site_stage_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt)
	if source_mode == "fabiaoqing":
		return build_fabiaoqing_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt, allow_category_fallback=allow_category_fallback)
	if source_mode == "soogif":
		return build_soogif_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt)
	if source_mode == "qudoutu":
		return build_qudoutu_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt)
	if source_mode == "diydoutu":
		return build_diydoutu_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt)
	return []


def normalize_hot_source_mode(source_mode: str) -> str:
	return LEGACY_SOURCE_MODE_ALIASES.get(source_mode, source_mode)


def current_stage_for_attempt(attempt: int) -> str:
	stage_index = min(attempt // 3, len(SITE_STAGE_SEQUENCE) - 1)
	return SITE_STAGE_SEQUENCE[stage_index]


def build_mixed_site_stage_plan(existing_count: int, stage: str, stage_attempt: int) -> list[tuple[str, list[dict[str, object]]]]:
	plan: list[tuple[str, list[dict[str, object]]]] = []
	plan.extend(build_fabiaoqing_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt, allow_category_fallback=stage == "series"))
	plan.extend(build_soogif_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt))
	plan.extend(build_qudoutu_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt))
	plan.extend(build_diydoutu_site_plan(existing_count=existing_count, stage=stage, stage_attempt=stage_attempt))
	return plan


def build_fabiaoqing_site_plan(existing_count: int, stage: str, stage_attempt: int, allow_category_fallback: bool) -> list[tuple[str, list[dict[str, object]]]]:
	stage_label = SITE_STAGE_LABELS[stage]
	if stage == "hot":
		return [(f"发表情-{stage_label}", to_payload(safe_fetch_items(fetch_hot_page, stage_attempt + 1)))]
	if stage == "abstract":
		return [(f"发表情-{stage_label}", to_payload(safe_fetch_items(fetch_random_hot_page)))]
	if stage == "funny":
		start_page = existing_count % 50 + stage_attempt * 4 + 1
		return [(f"发表情-{stage_label}", to_payload(safe_fetch_items(fetch_hot_page_pool, start_page=start_page, page_count=3)))]
	if allow_category_fallback:
		category_slug, _category_label = select_fabiaoqing_category_types(existing_count=existing_count, attempt=stage_attempt, category_count=1)[0]
		return [
			(
				f"发表情-{stage_label}",
				to_payload(
					safe_fetch_items(
						fetch_fabiaoqing_category_items,
						category_slug=category_slug,
						page=stage_attempt + 1,
						pack_limit=5,
						images_per_pack=10,
					)
				),
			),
		]
	return []


def build_soogif_site_plan(existing_count: int, stage: str, stage_attempt: int) -> list[tuple[str, list[dict[str, object]]]]:
	section_path, label = SOOGIF_STAGE_SECTIONS[stage]
	return [
		(label, to_payload(safe_fetch_items(fetch_soogif_section_items, section_path=section_path, existing_count=existing_count, stage_attempt=stage_attempt, top_k=30)))
	]


def build_qudoutu_site_plan(existing_count: int, stage: str, stage_attempt: int) -> list[tuple[str, list[dict[str, object]]]]:
	section_path, label = QUDOUTU_STAGE_SECTIONS[stage]
	return [
		(label, to_payload(safe_fetch_items(fetch_qudoutu_section_items, section_path=section_path, top_k=24 + stage_attempt * 6)))
	]


def build_diydoutu_site_plan(existing_count: int, stage: str, stage_attempt: int) -> list[tuple[str, list[dict[str, object]]]]:
	tag_or_mode, label = DIYDOUTU_STAGE_TAGS[stage]
	return [
		(label, to_payload(safe_fetch_items(fetch_diydoutu_stage_items, stage_key=tag_or_mode, stage=stage, existing_count=existing_count, stage_attempt=stage_attempt, pack_limit=4, images_per_pack=10)))
	]


def to_payload(items: Sequence[RemoteStickerItem]) -> list[dict[str, object]]:
	return [
		{
			"title": item.title,
			"tags": item.tags,
			"url": item.image_url,
			"detail_url": item.detail_url,
			"source_site": item.source_site,
		}
		for item in items
	]


def safe_fetch_items(fetcher: object, *args: object, **kwargs: object) -> list[RemoteStickerItem]:
	try:
		return list(fetcher(*args, **kwargs))
	except Exception:
		return []


def select_fabiaoqing_category_types(existing_count: int, attempt: int, category_count: int) -> list[tuple[str, str]]:
	if category_count <= 0:
		return []
	start_index = (existing_count + max(0, attempt - 3) * 2) % len(FABIAOQING_CATEGORY_TYPES)
	selected: list[tuple[str, str]] = []
	for offset in range(category_count):
		selected.append(FABIAOQING_CATEGORY_TYPES[(start_index + offset) % len(FABIAOQING_CATEGORY_TYPES)])
	return selected


def collect_text_input(text: str | None, text_file: str | None) -> str:
	parts: list[str] = []
	if text:
		parts.append(text)
	if text_file:
		path = Path(text_file).expanduser().resolve()
		if not path.exists():
			raise SystemExit(f"Text file does not exist: {path}")
		parts.append(path.read_text(encoding="utf-8"))
	return normalize_copy_text("\n".join(parts), preserve_newlines=True)


def split_text_into_segments(text: str) -> list[str]:
	lines = [normalize_copy_text(line) for line in text.splitlines() if normalize_copy_text(line)]
	if lines:
		return lines
	content = normalize_copy_text(text)
	if not content:
		return []
	return [content]


def split_long_text(text: str, target: int = 18) -> list[str]:
	parts = [part for part in re.split(r"([，,、])", text) if part]
	segments: list[str] = []
	current = ""
	for part in parts:
		candidate = f"{current}{part}"
		if current and visible_length(candidate) > target:
			segments.append(clean_text(current))
			current = part.lstrip()
		else:
			current = candidate
	if clean_text(current):
		segments.append(clean_text(current))
	return segments or [text]


def segment_texts_from_transcript(segments: Sequence[TranscriptSegment]) -> list[str]:
	buckets: list[str] = []
	current = ""
	for segment in segments:
		candidate = clean_text(f"{current} {segment.text}")
		should_split = current and (visible_length(candidate) >= 18 or ends_sentence(segment.text))
		if should_split:
			buckets.append(clean_text(current))
			current = segment.text
		else:
			current = candidate
	if clean_text(current):
		buckets.append(clean_text(current))
	return [bucket for bucket in buckets if bucket]


def ends_sentence(text: str) -> bool:
	return bool(re.search(r"[。！？!?；;]$", text))


def validate_audio_path(input_path: Path) -> None:
	if not input_path.exists():
		raise SystemExit(f"Input file does not exist: {input_path}")
	if input_path.suffix.lower() not in COMMON_AUDIO_EXTENSIONS:
		raise SystemExit(f"Unsupported file extension: {input_path.suffix}. Supported examples: {sorted(COMMON_AUDIO_EXTENSIONS)}")


def transcribe_audio(audio_path: Path, language_hint: str, model_size: str, beam_size: int) -> tuple[list[TranscriptSegment], str]:
	try:
		from faster_whisper import WhisperModel
	except ImportError as exc:
		raise SystemExit("Missing dependency faster-whisper. Install it first, for example: pip install faster-whisper") from exc

	model = WhisperModel(model_size, device="cpu", compute_type="int8")
	whisper_language = None if language_hint == "auto" else language_hint
	segments, info = model.transcribe(
		str(audio_path),
		beam_size=beam_size,
		language=whisper_language,
		vad_filter=True,
	)
	detected_language = info.language or (language_hint if language_hint != "auto" else "zh")
	cleaned_segments: list[TranscriptSegment] = []
	for segment in segments:
		text = clean_text(segment.text)
		if text:
			cleaned_segments.append(TranscriptSegment(start=float(segment.start), end=float(segment.end), text=text))
	if not cleaned_segments:
		raise SystemExit("Transcription returned no usable segments.")
	return cleaned_segments, normalize_language(detected_language)


def search_fabiaoqing(query_text: str, top_k: int) -> list[RemoteStickerItem]:
	search_url = build_fabiaoqing_search_url(query_text)
	html_text = fetch_text(search_url)
	entries = parse_fabiaoqing_search_results(html_text, top_k=max(top_k * 3, top_k))
	items: list[RemoteStickerItem] = []
	seen_images: set[str] = set()
	for title, detail_url, image_url in entries:
		if not image_url or image_url in seen_images:
			continue
		seen_images.add(image_url)
		items.append(
			RemoteStickerItem(
				title=title,
				detail_url=detail_url,
				image_url=image_url,
				tags=sorted(tokenize_text(title) | tokenize_text(query_text)),
			)
		)
		if len(items) >= max(1, top_k):
			break
	return items


def fetch_hot_page(page: int) -> list[RemoteStickerItem]:
	url = build_hot_page_url(page)
	html_text = fetch_text(url)
	entries = parse_fabiaoqing_search_results(html_text, top_k=120)
	return [
		RemoteStickerItem(title=title, detail_url=detail_url, image_url=image_url, tags=["热门"], source_site="fabiaoqing-hot")
		for title, detail_url, image_url in entries
	]


def fetch_random_hot_page() -> list[RemoteStickerItem]:
	url = urllib.parse.urljoin(FABIAOQING_BASE_URL, "biaoqing/randomlist.html")
	html_text = fetch_text(url)
	entries = parse_fabiaoqing_search_results(html_text, top_k=120)
	return [
		RemoteStickerItem(title=title, detail_url=detail_url, image_url=image_url, tags=["热门", "随机"], source_site="fabiaoqing-random")
		for title, detail_url, image_url in entries
	]


def fetch_hot_page_pool(start_page: int, page_count: int) -> list[RemoteStickerItem]:
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	for page in range(start_page, start_page + page_count):
		for item in fetch_hot_page(page):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(RemoteStickerItem(title=item.title, detail_url=item.detail_url, image_url=item.image_url, tags=["热门", "翻页池"], source_site="fabiaoqing-pool"))
	return items


def fetch_fabiaoqing_category_items(category_slug: str, page: int, pack_limit: int = 4, images_per_pack: int = 10) -> list[RemoteStickerItem]:
	list_url = build_fabiaoqing_category_url(category_slug, page)
	html_text = fetch_text(list_url)
	packs = parse_fabiaoqing_pack_list_results(html_text, top_k=pack_limit)
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	for pack_title, detail_url in packs:
		for item in safe_fetch_items(fetch_fabiaoqing_pack_detail_items, detail_url=detail_url, pack_title=pack_title, limit=images_per_pack):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(item)
	return items


def fetch_fabiaoqing_pack_detail_items(detail_url: str, pack_title: str, limit: int = 10) -> list[RemoteStickerItem]:
	html_text = fetch_text(detail_url)
	entries = parse_fabiaoqing_pack_detail_results(html_text, pack_title=pack_title, detail_url=detail_url, top_k=limit)
	return [
		RemoteStickerItem(
			title=title,
			detail_url=detail_url,
			image_url=image_url,
			tags=sorted(tokenize_text(title) | tokenize_text(pack_title) | {"分类", "表情包"}),
			source_site="fabiaoqing-category",
		)
		for title, image_url in entries
	]


def fetch_soogif_hot_pool(existing_count: int, keyword_count: int = 3, keyword_offset: int = 0, top_k: int = 40) -> list[RemoteStickerItem]:
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	for keyword in select_soogif_hot_keywords(existing_count=existing_count, keyword_count=keyword_count, keyword_offset=keyword_offset):
		for item in search_soogif(keyword, top_k=top_k):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(item)
	return items


def fetch_soogif_section_items(section_path: str, existing_count: int, stage_attempt: int, top_k: int = 30) -> list[RemoteStickerItem]:
	url = urllib.parse.urljoin(SOOGIF_BASE_URL, section_path)
	html_text = fetch_text(url)
	keywords = parse_soogif_section_keywords(html_text, top_k=max(6, top_k // 3))
	if not keywords:
		return []
	start_index = (existing_count + stage_attempt * 2) % len(keywords)
	selected_keywords: list[str] = []
	for offset in range(min(4, len(keywords))):
		selected_keywords.append(keywords[(start_index + offset) % len(keywords)])
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	per_keyword_top_k = max(6, top_k // max(1, len(selected_keywords)))
	for keyword in selected_keywords:
		for item in search_soogif(keyword, top_k=per_keyword_top_k):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(item)
	return items


def fetch_qudoutu_hot_pool(existing_count: int, attempt: int = 0, per_section_limit: int = 24) -> list[RemoteStickerItem]:
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	for section_path, _label in select_qudoutu_sections(existing_count=existing_count, attempt=attempt, section_count=3):
		for item in fetch_qudoutu_section_items(section_path=section_path, top_k=per_section_limit):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(item)
	return items


def fetch_diydoutu_stage_items(stage_key: str, stage: str, existing_count: int, stage_attempt: int, pack_limit: int = 4, images_per_pack: int = 10) -> list[RemoteStickerItem]:
	if stage_key == "latest-bqb":
		return fetch_diydoutu_pack_items(page=max(1, stage_attempt + 1), pack_limit=pack_limit, images_per_pack=images_per_pack)
	return fetch_diydoutu_tag_items(tag=stage_key, top_k=max(18, pack_limit * images_per_pack))


def fetch_diydoutu_pack_items(page: int, pack_limit: int = 4, images_per_pack: int = 10) -> list[RemoteStickerItem]:
	url = build_diydoutu_pack_list_url(page)
	html_text = fetch_text(url)
	packs = parse_diydoutu_pack_list_results(html_text, top_k=pack_limit)
	items: list[RemoteStickerItem] = []
	seen: set[str] = set()
	for pack_title, detail_url in packs:
		for item in safe_fetch_items(fetch_diydoutu_pack_detail_items, detail_url=detail_url, pack_title=pack_title, limit=images_per_pack):
			if item.image_url in seen:
				continue
			seen.add(item.image_url)
			items.append(item)
	return items


def fetch_diydoutu_pack_detail_items(detail_url: str, pack_title: str, limit: int = 10) -> list[RemoteStickerItem]:
	html_text = fetch_text(detail_url)
	entries = parse_diydoutu_pack_detail_results(html_text, pack_title=pack_title, top_k=limit)
	return [
		RemoteStickerItem(
			title=title,
			detail_url=detail_url,
			image_url=image_url,
			tags=sorted(tokenize_text(title) | tokenize_text(pack_title) | {"表情包", "系列"}),
			source_site="diydoutu-pack",
		)
		for title, image_url in entries
	]


def fetch_diydoutu_tag_items(tag: str, top_k: int) -> list[RemoteStickerItem]:
	url = build_diydoutu_tag_url(tag)
	html_text = fetch_text(url)
	entries = parse_diydoutu_tag_results(html_text, top_k=top_k)
	return [
		RemoteStickerItem(
			title=title,
			detail_url=detail_url,
			image_url=image_url,
			tags=sorted(tokenize_text(title) | tokenize_text(tag) | {"表情包"}),
			source_site="diydoutu-tag",
		)
		for title, detail_url, image_url in entries
	]


def select_qudoutu_sections(existing_count: int, attempt: int, section_count: int) -> list[tuple[str, str]]:
	if section_count <= 0:
		return []
	start_index = (existing_count + attempt * 2) % len(QUDOUTU_SECTION_PATHS)
	selected: list[tuple[str, str]] = []
	for offset in range(section_count):
		selected.append(QUDOUTU_SECTION_PATHS[(start_index + offset) % len(QUDOUTU_SECTION_PATHS)])
	return selected


def fetch_qudoutu_section_items(section_path: str, top_k: int) -> list[RemoteStickerItem]:
	url = build_qudoutu_section_url(section_path)
	html_text = fetch_text(url)
	entries = parse_qudoutu_section_results(html_text, top_k=top_k)
	return [
		RemoteStickerItem(
			title=title,
			detail_url=detail_url,
			image_url=image_url,
			tags=sorted(tokenize_text(title) | tokenize_text(section_path) | {"热门", "表情包"}),
			source_site="qudoutu-hot",
		)
		for title, detail_url, image_url in entries
	]


def select_soogif_hot_keywords(existing_count: int, keyword_count: int, keyword_offset: int = 0) -> list[str]:
	if keyword_count <= 0:
		return []
	start_index = (existing_count + keyword_offset) % len(SOOGIF_HOT_KEYWORDS)
	selected: list[str] = []
	for offset in range(keyword_count):
		selected.append(SOOGIF_HOT_KEYWORDS[(start_index + offset) % len(SOOGIF_HOT_KEYWORDS)])
	return selected


def search_soogif(query_text: str, top_k: int) -> list[RemoteStickerItem]:
	search_url = build_soogif_search_url(query_text)
	html_text = fetch_text(search_url)
	entries = parse_soogif_search_results(html_text, top_k=max(top_k * 2, top_k))
	items: list[RemoteStickerItem] = []
	seen_images: set[str] = set()
	for title, detail_url, image_url in entries:
		if not image_url or image_url in seen_images:
			continue
		seen_images.add(image_url)
		items.append(
			RemoteStickerItem(
				title=title,
				detail_url=detail_url,
				image_url=image_url,
				tags=sorted(tokenize_text(title) | tokenize_text(query_text) | {"热门", "动图"}),
				source_site="soogif-hot",
			)
		)
		if len(items) >= max(1, top_k):
			break
	return items


def build_hot_page_url(page: int) -> str:
	if page <= 1:
		return urllib.parse.urljoin(FABIAOQING_BASE_URL, "biaoqing")
	return urllib.parse.urljoin(FABIAOQING_BASE_URL, f"biaoqing/lists/page/{page}.html")


def build_fabiaoqing_category_url(category_slug: str, page: int) -> str:
	base = f"bqb/lists/type/{category_slug}.html"
	if page <= 1:
		return urllib.parse.urljoin(FABIAOQING_BASE_URL, base)
	return urllib.parse.urljoin(FABIAOQING_BASE_URL, f"bqb/lists/type/{category_slug}/page/{page}.html")


def build_fabiaoqing_search_url(query_text: str) -> str:
	keyword = urllib.parse.quote(query_text)
	return f"{FABIAOQING_BASE_URL}search/bqb/keyword/{keyword}/type/bq.html"


def build_soogif_search_url(query_text: str) -> str:
	keyword = urllib.parse.quote(query_text)
	return urllib.parse.urljoin(SOOGIF_BASE_URL, f"search/{keyword}")


def build_qudoutu_section_url(section_path: str) -> str:
	return urllib.parse.urljoin(QUDOUTU_BASE_URL, f"{section_path}/")


def build_diydoutu_pack_list_url(page: int) -> str:
	if page <= 1:
		return urllib.parse.urljoin(DIYDOUTU_BASE_URL, "diy/bqb")
	return urllib.parse.urljoin(DIYDOUTU_BASE_URL, f"diy/bqb?page={page}")


def build_diydoutu_tag_url(tag: str) -> str:
	return urllib.parse.urljoin(DIYDOUTU_BASE_URL, f"tag/{urllib.parse.quote(tag)}")


def fetch_text(url: str, timeout: float = 15.0) -> str:
	request = urllib.request.Request(
		url,
		headers={
			"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0 Safari/537.36",
			"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
		},
	)
	try:
		with urllib.request.urlopen(request, timeout=timeout) as response:
			charset = response.headers.get_content_charset() or "utf-8"
			return response.read().decode(charset, errors="ignore")
	except (urllib.error.URLError, ssl.SSLError) as exc:
		curl_text = fetch_text_with_curl(url, timeout=timeout)
		if curl_text:
			return curl_text
		raise exc


def fetch_text_with_curl(url: str, timeout: float = 15.0) -> str:
	command = [
		"curl",
		"-L",
		"-k",
		"--silent",
		"--show-error",
		"--max-time",
		str(int(timeout)),
		"-A",
		"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0 Safari/537.36",
		url,
	]
	try:
		result = subprocess.run(command, check=True, capture_output=True, text=True)
		return result.stdout
	except (OSError, subprocess.CalledProcessError):
		return ""


def parse_fabiaoqing_search_results(html_text: str, top_k: int) -> list[tuple[str, str, str]]:
	pattern = re.compile(
		r'<a[^>]+href="(?P<href>/biaoqing/detail/id/\d+\.html|https?://fabiaoqing\.com/biaoqing/detail/id/\d+\.html)"[^>]+title="(?P<title>[^"]+)"[^>]*>\s*<img[^>]+data-original="(?P<image>https?://[^"]+)"',
		flags=re.IGNORECASE | re.DOTALL,
	)
	results: list[tuple[str, str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(FABIAOQING_BASE_URL, html.unescape(match.group("href")))
		image_url = html.unescape(match.group("image")).strip()
		if image_url in seen:
			continue
		title = clean_html_text(match.group("title"))
		if not title:
			continue
		seen.add(image_url)
		results.append((title, detail_url, image_url))
		if len(results) >= top_k:
			break
	return results


def parse_fabiaoqing_pack_list_results(html_text: str, top_k: int) -> list[tuple[str, str]]:
	pattern = re.compile(
		r'<a href="(?P<href>/bqb/detail/id/\d+\.html)" class="bqba" title="(?P<title>[^"]+)"',
		flags=re.IGNORECASE,
	)
	results: list[tuple[str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(FABIAOQING_BASE_URL, html.unescape(match.group("href")))
		if detail_url in seen:
			continue
		seen.add(detail_url)
		title = clean_html_text(match.group("title"))
		if not title:
			continue
		results.append((title, detail_url))
		if len(results) >= top_k:
			break
	return results


def parse_fabiaoqing_pack_detail_results(html_text: str, pack_title: str, detail_url: str, top_k: int) -> list[tuple[str, str]]:
	pattern = re.compile(
		r'<img[^>]+class="[^"]*bqbppdetail[^"]*"[^>]+data-original="(?P<image>https?://[^"]+)"[^>]+title="(?P<title>[^"]*)"',
		flags=re.IGNORECASE,
	)
	results: list[tuple[str, str]] = []
	seen: set[str] = set()
	for index, match in enumerate(pattern.finditer(html_text), start=1):
		image_url = html.unescape(match.group("image")).strip()
		if not image_url or image_url in seen:
			continue
		seen.add(image_url)
		raw_title = clean_html_text(match.group("title"))
		title = raw_title or f"{pack_title}_{index}"
		results.append((title, image_url))
		if len(results) >= top_k:
			break
	return results


def parse_soogif_search_results(html_text: str, top_k: int) -> list[tuple[str, str, str]]:
	pattern = re.compile(
		r'<a href="(?P<href>/materialPage/[^"]+)" class="image-item"[^>]*title="(?P<title>[^"]+)"[^>]*>.*?<img[^>]+src="(?P<image>https?://[^"?]+\.gif(?:\?[^"]*)?)"[^>]*>.*?(?:<button[^>]+data-link="(?P<data_link>https?://[^"?]+\.gif(?:\?[^"]*)?)")?',
		flags=re.IGNORECASE | re.DOTALL,
	)
	results: list[tuple[str, str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(SOOGIF_BASE_URL, html.unescape(match.group("href")))
		image_url = html.unescape(match.group("data_link") or match.group("image")).strip()
		if image_url in seen:
			continue
		title = clean_html_text(match.group("title"))
		if not title:
			continue
		seen.add(image_url)
		results.append((title, detail_url, image_url))
		if len(results) >= top_k:
			break
	return results


def parse_soogif_section_keywords(html_text: str, top_k: int) -> list[str]:
	pattern = re.compile(
		r'<a[^>]+class="column-item image"[^>]+href="/search/(?P<keyword>[^"]+)"[^>]*title="(?P<title>[^"]*)"',
		flags=re.IGNORECASE,
	)
	results: list[str] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		keyword = clean_html_text(urllib.parse.unquote(html.unescape(match.group("keyword"))))
		title = clean_html_text(match.group("title"))
		value = title or keyword
		if not value or value in seen:
			continue
		seen.add(value)
		results.append(value)
		if len(results) >= top_k:
			break
	return results


def parse_qudoutu_section_results(html_text: str, top_k: int) -> list[tuple[str, str, str]]:
	pattern = re.compile(
		r'<a href="(?P<href>/\d+\.html)" class="Link"><img alt="(?P<title>[^"]*)" title="(?P<title2>[^"]*)" src="(?P<image>(?:https?://[^" ]+|/static/[^" ]+))"',
		flags=re.IGNORECASE,
	)
	results: list[tuple[str, str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(QUDOUTU_BASE_URL, html.unescape(match.group("href")))
		image_url = urllib.parse.urljoin(QUDOUTU_BASE_URL, html.unescape(match.group("image")).strip())
		if image_url in seen:
			continue
		title = clean_html_text(match.group("title2") or match.group("title"))
		if not title:
			continue
		seen.add(image_url)
		results.append((title, detail_url, image_url))
		if len(results) >= top_k:
			break
	return results


def parse_diydoutu_pack_list_results(html_text: str, top_k: int) -> list[tuple[str, str]]:
	pattern = re.compile(
		r'<a href=(?P<href>/diy/bqb/\d+) title="(?P<title>[^"]+)"',
		flags=re.IGNORECASE,
	)
	results: list[tuple[str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(DIYDOUTU_BASE_URL, html.unescape(match.group("href")))
		if detail_url in seen:
			continue
		seen.add(detail_url)
		title = clean_html_text(match.group("title"))
		if not title:
			continue
		results.append((title, detail_url))
		if len(results) >= top_k:
			break
	return results


def parse_diydoutu_pack_detail_results(html_text: str, pack_title: str, top_k: int) -> list[tuple[str, str]]:
	pattern = re.compile(
		r'<img[^>]+data-src="(?P<image>https?://www\.diydoutu\.com/[^\"]+)"[^>]+alt="(?P<title>[^"]*)"',
		flags=re.IGNORECASE,
	)
	results: list[tuple[str, str]] = []
	seen: set[str] = set()
	for index, match in enumerate(pattern.finditer(html_text), start=1):
		image_url = html.unescape(match.group("image")).strip()
		if not image_url or image_url in seen:
			continue
		seen.add(image_url)
		title = clean_html_text(match.group("title")) or f"{pack_title}_{index}"
		results.append((title, image_url))
		if len(results) >= top_k:
			break
	return results


def parse_diydoutu_tag_results(html_text: str, top_k: int) -> list[tuple[str, str, str]]:
	pattern = re.compile(
		r'<a href=(?P<href>/diy/biaoqing/\d+)[^>]*title="(?P<title>[^"]+)"[^>]*>\s*<img[^>]+data-src="(?P<image>https?://www\.diydoutu\.com/[^\"]+)"',
		flags=re.IGNORECASE | re.DOTALL,
	)
	results: list[tuple[str, str, str]] = []
	seen: set[str] = set()
	for match in pattern.finditer(html_text):
		detail_url = urllib.parse.urljoin(DIYDOUTU_BASE_URL, html.unescape(match.group("href")))
		image_url = html.unescape(match.group("image")).strip()
		if not image_url or image_url in seen:
			continue
		title = clean_html_text(match.group("title"))
		if not title:
			continue
		seen.add(image_url)
		results.append((title, detail_url, image_url))
		if len(results) >= top_k:
			break
	return results


def download_stickers(items: Sequence[dict[str, object]], output_dir: Path, max_new: int | None = None) -> list[dict[str, object]]:
	existing_stems, existing_hashes = collect_existing_sticker_signatures(output_dir)
	downloaded: list[dict[str, object]] = []
	for entry in items:
		if max_new is not None and len(downloaded) >= max_new:
			break
		url = str(entry.get("url") or "").strip()
		if not url:
			continue
		title = clean_text(str(entry.get("title") or entry.get("name") or "sticker"))
		stem = sanitize_title_for_filename(title)
		if stem in existing_stems:
			continue
		extension = detect_extension(url)
		destination = output_dir / f"{stem}{extension}"
		temp_destination = output_dir / f".{stem}.part{extension}"
		if not download_url_to_path(url, temp_destination, referer=str(entry.get("detail_url") or "https://fabiaoqing.com/")):
			remove_file_if_exists(temp_destination)
			continue
		file_hash = hash_file(temp_destination)
		if not file_hash or file_hash in existing_hashes:
			remove_file_if_exists(temp_destination)
			continue
		temp_destination.replace(destination)
		existing_stems.add(stem)
		existing_hashes.add(file_hash)
		downloaded.append(
			{
				"title": title,
				"url": url,
				"path": str(destination),
				"tags": normalize_tags(entry.get("tags")),
			}
		)
	return downloaded


def collect_existing_sticker_signatures(output_dir: Path) -> tuple[set[str], set[str]]:
	output_dir.mkdir(parents=True, exist_ok=True)
	stems: set[str] = set()
	hashes: set[str] = set()
	for path in output_dir.iterdir():
		if not path.is_file() or path.name.startswith("."):
			continue
		stems.add(path.stem)
		file_hash = hash_file(path)
		if file_hash:
			hashes.add(file_hash)
	return stems, hashes


def count_image_files(output_dir: Path) -> int:
	if not output_dir.exists():
		return 0
	return sum(1 for path in output_dir.iterdir() if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS)


def hash_file(path: Path) -> str:
	hasher = hashlib.sha256()
	try:
		with path.open("rb") as handle:
			for chunk in iter(lambda: handle.read(65536), b""):
				hasher.update(chunk)
	except OSError:
		return ""
	return hasher.hexdigest()


def remove_file_if_exists(path: Path) -> None:
	try:
		if path.exists():
			path.unlink()
	except OSError:
		pass


def download_url_to_path(url: str, destination: Path, referer: str = "https://fabiaoqing.com/") -> bool:
	destination.parent.mkdir(parents=True, exist_ok=True)
	request = urllib.request.Request(
		url,
		headers={
			"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0 Safari/537.36",
			"Referer": referer,
			"Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
		},
	)
	try:
		with urllib.request.urlopen(request, timeout=20) as response:
			content_type = response.headers.get("Content-Type", "")
			if "image" not in content_type.lower() and not url.startswith("file://"):
				return download_with_curl(url, destination, referer=referer)
			destination.write_bytes(response.read())
			return True
	except (urllib.error.URLError, ValueError, OSError):
		return download_with_curl(url, destination, referer=referer)


def download_with_curl(url: str, destination: Path, referer: str = "https://fabiaoqing.com/") -> bool:
	command = [
		"curl",
		"-L",
		"--silent",
		"--show-error",
		"--fail",
		"--max-time",
		"30",
		"-A",
		"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0 Safari/537.36",
		"-e",
		referer,
		url,
		"-o",
		str(destination),
	]
	try:
		subprocess.run(command, check=True, capture_output=True, text=True)
		return destination.exists() and destination.stat().st_size > 0
	except (OSError, subprocess.CalledProcessError):
		return False


def load_metadata_entries(metadata_path: str) -> list[dict[str, object]]:
	path = Path(metadata_path).expanduser().resolve()
	if not path.exists():
		raise SystemExit(f"Metadata file does not exist: {path}")
	if path.suffix.lower() == ".json":
		data = json.loads(path.read_text(encoding="utf-8"))
		if isinstance(data, dict):
			items = data.get("items", [])
			if not isinstance(items, list):
				raise SystemExit("JSON metadata must contain an 'items' array or be a plain list.")
			return [ensure_mapping(item) for item in items]
		if isinstance(data, list):
			return [ensure_mapping(item) for item in data]
	if path.suffix.lower() == ".csv":
		with path.open("r", encoding="utf-8-sig", newline="") as handle:
			reader = csv.DictReader(handle)
			return [dict(row) for row in reader]
	raise SystemExit("Metadata must be a JSON or CSV file.")


def build_web_keyword_query(query_text: str) -> str:
	compact = normalize_copy_text(query_text)
	canonical_keyword = find_canonical_keyword(compact)
	if canonical_keyword:
		return canonical_keyword
	priority_terms = [token for token in tokenize_text(compact) if token in SYNONYM_MAP]
	if priority_terms:
		return " ".join(sorted(priority_terms, key=lambda item: (len(item), item))[:2])
	if visible_cjk_length(compact) <= 10 and len(compact.split()) <= 4:
		return compact
	chunks = [chunk for chunk in TOKEN_SPLIT_PATTERN.split(compact) if chunk]
	if chunks:
		return " ".join(chunks[:2])[:16]
	return compact[:16]


def find_canonical_keyword(text: str) -> str:
	normalized = normalize_copy_text(text).lower()
	for canonical, aliases in CANONICAL_KEYWORD_RULES.items():
		for alias in aliases:
			if alias.lower() in normalized:
				return canonical
	return ""


def ensure_mapping(value: object) -> dict[str, object]:
	if not isinstance(value, dict):
		raise SystemExit("Metadata entries must be objects.")
	return value


def normalize_tags(value: object) -> list[str]:
	if value is None:
		return []
	if isinstance(value, str):
		return sorted(tokenize_text(value))
	if isinstance(value, Iterable):
		combined: set[str] = set()
		for part in value:
			combined.update(tokenize_text(str(part)))
		return sorted(combined)
	raise SystemExit("Unsupported tags format in metadata.")


def tokenize_text(text: str) -> set[str]:
	normalized = clean_text(text).lower()
	tokens = {token for token in TOKEN_SPLIT_PATTERN.split(normalized) if token}
	tokens.update(extract_cjk_tokens(normalized))
	return {token for token in tokens if len(token) >= 1}


def extract_cjk_tokens(text: str) -> set[str]:
	buffer = "".join(ch for ch in text if "\u4e00" <= ch <= "\u9fff")
	if not buffer:
		return set()
	tokens = {buffer}
	for size in (2, 3, 4):
		for index in range(len(buffer) - size + 1):
			tokens.add(buffer[index : index + size])
	return tokens


def clean_html_text(value: str) -> str:
	text = re.sub(r"<[^>]+>", " ", value)
	return clean_text(html.unescape(text))


def clean_text(text: str, collapse_newlines: bool = True) -> str:
	value = text or ""
	if collapse_newlines:
		value = re.sub(r"\s+", " ", value)
		return value.strip()
	value = re.sub(r"[\t\r\f\v]+", " ", value)
	value = re.sub(r"\n{3,}", "\n\n", value)
	return value.strip()


def normalize_copy_text(text: str, preserve_newlines: bool = False) -> str:
	value = text or ""
	if preserve_newlines:
		lines = [normalize_copy_text(line, preserve_newlines=False) for line in value.splitlines()]
		return "\n".join(line for line in lines if line)
	value = clean_text(value)
	value = re.sub(r"[，,、；;：:]+", " ", value)
	value = re.sub(r"[。！？!?~～…]+", " ", value)
	value = re.sub(r"[()（）\[\]【】{}<>《》\"'“”‘’]+", " ", value)
	value = re.sub(r"\s+", " ", value).strip()
	return value


def slugify(text: str) -> str:
	value = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", clean_text(text)).strip("_")
	return value[:60]


def sanitize_title_for_filename(title: str) -> str:
	value = re.sub(r"[\\/:*?\"<>|]+", "_", clean_text(title)).strip(" .")
	value = re.sub(r"\s+", "_", value)
	return value[:120] or "sticker"


def build_folder_name(text: str) -> str:
	return slugify(text) or "segment"


def detect_extension(url: str) -> str:
	match = re.search(r"(\.[A-Za-z0-9]+)(?:$|\?)", url)
	if match and match.group(1).lower() in IMAGE_EXTENSIONS:
		return match.group(1).lower()
	return ".png"


def normalize_language(language: str) -> str:
	language = (language or "").lower()
	if language.startswith("zh"):
		return "zh"
	if language.startswith("en"):
		return "en"
	return "zh"


def visible_length(text: str) -> int:
	return len(re.sub(r"\s+", "", text))


def visible_cjk_length(text: str) -> int:
	return len("".join(ch for ch in text if "\u4e00" <= ch <= "\u9fff"))


if __name__ == "__main__":
	try:
		raise SystemExit(main())
	except KeyboardInterrupt:
		raise SystemExit(130)
