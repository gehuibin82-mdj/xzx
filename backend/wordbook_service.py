"""
生词本 API — CRUD 操作
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional
from database import get_db
import models
import auth

router = APIRouter(prefix="/api/word-book", tags=["生词本"])


class WordBookAdd(BaseModel):
    """加入生词本请求"""
    word: str = Field(..., min_length=1, max_length=100)
    phonetic: str = Field(default="")
    translation: str = Field(default="")
    context: str = Field(default="")
    video_hash: str = Field(default="")


class WordBookItem(BaseModel):
    id: int
    word: str
    phonetic: str = ""
    translation: str = ""
    context: str = ""
    video_hash: str = ""


@router.post("")
def add_to_word_book(
    req: WordBookAdd,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """加入生词本（重复单词自动更新）"""
    existing = db.query(models.WordBook).filter(
        models.WordBook.user_id == current_user.id,
        models.WordBook.word == req.word.strip().lower()
    ).first()

    if existing:
        # 更新已有记录
        if req.phonetic:
            existing.phonetic = req.phonetic
        if req.translation:
            existing.translation = req.translation
        if req.context:
            existing.context = req.context
        if req.video_hash:
            existing.video_hash = req.video_hash
        db.commit()
        return {"success": True, "message": "生词已更新", "id": existing.id}
    else:
        item = models.WordBook(
            user_id=current_user.id,
            word=req.word.strip().lower(),
            phonetic=req.phonetic,
            translation=req.translation,
            context=req.context,
            video_hash=req.video_hash
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return {"success": True, "message": "已加入生词本", "id": item.id}


@router.get("")
def get_word_book(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """获取生词本列表"""
    print(f"[DEBUG get_word_book] current_user={current_user.id} username={getattr(current_user, 'username', '?')}")
    items = db.query(models.WordBook).filter(
        models.WordBook.user_id == current_user.id
    ).order_by(models.WordBook.created_at.desc()).all()
    print(f"[DEBUG get_word_book] found {len(items)} items for user_id={current_user.id}")

    return [{
        "id": item.id,
        "word": item.word,
        "phonetic": item.phonetic,
        "translation": item.translation,
        "context": item.context,
        "video_hash": item.video_hash,
        "created_at": item.created_at.isoformat() if item.created_at else ""
    } for item in items]


@router.delete("/{item_id}")
def delete_from_word_book(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """从生词本删除"""
    item = db.query(models.WordBook).filter(
        models.WordBook.id == item_id,
        models.WordBook.user_id == current_user.id
    ).first()

    if not item:
        raise HTTPException(status_code=404, detail="生词不存在")

    db.delete(item)
    db.commit()
    return {"success": True, "message": "已从生词本删除"}


@router.get("/check/{word}")
def check_in_word_book(
    word: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth.get_current_user)
):
    """检查单词是否在生词本中"""
    exists = db.query(models.WordBook).filter(
        models.WordBook.user_id == current_user.id,
        models.WordBook.word == word.strip().lower()
    ).first() is not None

    return {"in_word_book": exists}
