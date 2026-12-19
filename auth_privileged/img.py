from options_select.file_img import img_creat, save_image, timestamp_name  # noqa: F401
from account.img import id_fle_delete  # noqa: F401

# удалён дублирующий блокирующий код (PIL/чтение файла в event loop).
# Используйте options_select.file_img.save_image / item.img.img.