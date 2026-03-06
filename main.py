import flet as ft
import shutil
import os
import threading
import tkinter as tk
from tkinter import filedialog
import time  # 【追加】時間を計測して二重発火を防ぐ！
from scanner import scan_old_dev_junk, scan_media_files
from media import get_video_thumbnail

def main(page: ft.Page):
    page.title = "Local File Sweeper"
    page.window_width = 850
    page.window_height = 750
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 20

    current_target_dir = ft.Text("フォルダが選択されていません", color=ft.Colors.GREY_400)
    dev_junk_list = ft.ListView(expand=True, spacing=10)
    media_list = ft.GridView(expand=True, runs_count=5, max_extent=200, spacing=10, run_spacing=10, child_aspect_ratio=0.65)
    
    progress_ring = ft.ProgressRing(visible=False, width=20, height=20, value=0)
    status_text = ft.Text("", color=ft.Colors.AMBER_400, size=12)

    selected_for_deletion = {}

    def update_bulk_delete_btn():
        count = len(selected_for_deletion)
        btn_bulk_delete.text = f"選択した項目を削除 ({count}件)"
        btn_bulk_delete.disabled = (count == 0)
        page.update()

    def execute_bulk_delete(e):
        def close_dlg(e):
            dlg_modal.open = False
            page.update()

        def confirm(e):
            for path, card in list(selected_for_deletion.items()):
                try:
                    if os.path.isdir(path):
                        shutil.rmtree(path)
                    else:
                        os.remove(path)
                    if card in dev_junk_list.controls:
                        dev_junk_list.controls.remove(card)
                    if card in media_list.controls:
                        media_list.controls.remove(card)
                except Exception as ex:
                    print(f"Failed to delete {path}: {ex}")
            
            selected_for_deletion.clear()
            update_bulk_delete_btn()
            dlg_modal.open = False
            page.update()

        dlg_modal = ft.AlertDialog(
            modal=True,
            title=ft.Text("一括削除の確認"),
            content=ft.Text(f"選択した {len(selected_for_deletion)} 件のデータを完全に削除しますか？"),
            actions=[
                ft.TextButton("キャンセル", on_click=close_dlg),
                ft.TextButton("一括削除する", on_click=confirm, style=ft.ButtonStyle(color=ft.Colors.RED)),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.overlay.append(dlg_modal)
        dlg_modal.open = True
        page.update()

    btn_bulk_delete = ft.Button("選択した項目を削除 (0件)", icon=ft.Icons.DELETE_SWEEP, color=ft.Colors.RED_400, disabled=True, on_click=execute_bulk_delete)

    def update_status(percent, msg):
        progress_ring.value = percent
        status_text.value = f"{msg} {int(percent * 100)}%"
        page.update()

    # --- チェックボックスの処理を「本物」に戻し、二重発火を無効化 ---
    def create_junk_card(item):
        card = ft.Card()
        chk = ft.Checkbox(value=False)
        last_toggle = [0] # 最後にクリックした時間を記録

        def toggle_card(e):
            now = time.time()
            # 0.1秒以内に連続でイベントが来たら「裏側のバブリング」なので無視する！
            if now - last_toggle[0] < 0.1:
                return
            last_toggle[0] = now

            # ユーザーがカードの「枠」をクリックした場合は、手動でチェックを反転させる
            if e.control != chk:
                chk.value = not chk.value
                chk.update()
            
            if chk.value:
                selected_for_deletion[item['path']] = card
            else:
                selected_for_deletion.pop(item['path'], None)
            update_bulk_delete_btn()

        chk.on_change = toggle_card

        card.content = ft.Container(
            padding=10,
            on_click=toggle_card,
            ink=True, # フワッと広がる波紋エフェクト
            content=ft.Row([
                chk,
                ft.Column([
                    ft.Text(f"{item['name']} ({item['size_str']})", weight=ft.FontWeight.BOLD, color=ft.Colors.AMBER),
                    ft.Text(f"最終更新: {item['last_modified']} | 場所: {item['path']}", size=11, color=ft.Colors.GREY_500),
                ])
            ])
        )
        return card

    def create_media_card(item):
        card = ft.Card()
        chk = ft.Checkbox(value=False)
        last_toggle = [0]

        def toggle_card(e):
            now = time.time()
            if now - last_toggle[0] < 0.1:
                return
            last_toggle[0] = now

            if e.control != chk:
                chk.value = not chk.value
                chk.update()
            
            if chk.value:
                selected_for_deletion[item['path']] = card
            else:
                selected_for_deletion.pop(item['path'], None)
            update_bulk_delete_btn()

        chk.on_change = toggle_card

        if item['ext'] == '.mp4':
            b64_thumb = get_video_thumbnail(item['path'])
            if b64_thumb:
                preview = ft.Image(src=f"data:image/jpeg;base64,{b64_thumb}", width=150, height=100, fit="cover")
            else:
                preview = ft.Icon(ft.Icons.MOVIE, size=50, color=ft.Colors.BLUE_400)
            
            def play_video(e, p=item['path']):
                # 動画再生ボタンを押した時は、カード全体が選択されるのを防ぐ！
                last_toggle[0] = time.time()
                os.startfile(p)

            play_btn = ft.IconButton(icon=ft.Icons.PLAY_CIRCLE_FILL, icon_color=ft.Colors.GREEN_400, on_click=play_video)
            action_row = ft.Row([chk, play_btn], alignment=ft.MainAxisAlignment.CENTER)
        else:
            preview = ft.Image(src=item['path'], width=150, height=100, fit="cover")
            action_row = ft.Row([chk], alignment=ft.MainAxisAlignment.CENTER)

        card.content = ft.Container(
            padding=10,
            on_click=toggle_card,
            ink=True,
            content=ft.Column([
                preview,
                ft.Text(f"{item['name'][:15]}...", size=12, weight=ft.FontWeight.BOLD, tooltip=item['name']),
                ft.Text(item['size_str'], size=12, color=ft.Colors.AMBER),
                action_row
            ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        )
        return card

    def scan_task(target_path):
        from scanner import count_total_items
        progress_ring.value = None
        status_text.value = "全体のファイル数を事前計算中... (しばらくお待ちください)"
        page.update()
        
        total_items = count_total_items(target_path)

        junk_results = scan_old_dev_junk(target_path, 365, update_status, total_items)
        media_results = scan_media_files(target_path, update_status, total_items)

        progress_ring.value = None
        status_text.value = "画面を構築中..."
        page.update()

        for item in junk_results:
            dev_junk_list.controls.append(create_junk_card(item))

        for item in media_results:
            media_list.controls.append(create_media_card(item))

        progress_ring.visible = False
        status_text.value = f"完了！ (残骸: {len(junk_results)}件, メディア: {len(media_results)}件)"
        page.update()

    def run_scan():
        if current_target_dir.value == "フォルダが選択されていません": return
        progress_ring.visible = True
        status_text.value = "準備中..."
        dev_junk_list.controls.clear()
        media_list.controls.clear()
        selected_for_deletion.clear()
        update_bulk_delete_btn()
        page.update()
        threading.Thread(target=scan_task, args=(current_target_dir.value,), daemon=True).start()

    def pick_folder_native(e):
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        folder_path = filedialog.askdirectory(title="対象フォルダを選択")
        root.destroy()
        if folder_path:
            current_target_dir.value = folder_path
            current_target_dir.color = ft.Colors.GREEN_400
            run_scan()

    header = ft.Row([
        ft.Button("対象フォルダを選択", icon=ft.Icons.FOLDER_OPEN, on_click=pick_folder_native),
        current_target_dir,
    ])
    status_row = ft.Row([progress_ring, status_text])

    dev_container = ft.Container(content=dev_junk_list, padding=10, expand=True, visible=True)
    media_container = ft.Container(content=media_list, padding=10, expand=True, visible=False)

    def switch_view(e):
        dev_container.visible = (e.control.data == "dev")
        media_container.visible = (e.control.data == "media")
        btn_dev.color = ft.Colors.BLUE_400 if e.control.data == "dev" else ft.Colors.WHITE
        btn_media.color = ft.Colors.BLUE_400 if e.control.data == "media" else ft.Colors.WHITE
        page.update()

    btn_dev = ft.Button("開発の残骸", icon=ft.Icons.DATA_USAGE, data="dev", on_click=switch_view, color=ft.Colors.BLUE_400)
    btn_media = ft.Button("メディア", icon=ft.Icons.PERM_MEDIA, data="media", on_click=switch_view, color=ft.Colors.WHITE)
    view_switcher = ft.Row([btn_dev, btn_media, ft.Container(expand=True), btn_bulk_delete])

    page.add(
        ft.Text("Local File Sweeper", size=28, weight=ft.FontWeight.BOLD),
        header,
        status_row,
        ft.Divider(),
        view_switcher,
        dev_container,
        media_container
    )

ft.run(main)