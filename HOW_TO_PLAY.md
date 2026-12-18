# VoyagerCoverWork — рабочая копия

Базис: копия `VoyagerCoverTest` (Voyager Cover System).  
CoverPursuit и эталон `VoyagerCoverTest` **не** меняются.

## Открыть

`D:\PROJECT\VoyagerCoverWork\VoyagerCoverWork.uproject` → UE 5.9  
Карта: `/Game/Voyager/Demo/Levels/LevelCover` → Play

## Локация

Две крыши зданий и мост между ними:
- игрок появляется на крыше **A** (`PlayerStart`)
- крупный враг — на крыше **B** (`BP_GiantPursuer`)
- перейти с одной крыши на другую можно по мосту
- бордюров на мосту нет; края, с которых можно упасть, закрыты невидимыми стенами
- к укрытию можно прижаться только у **оранжевых** блоков; серые крыши, стены и мост укрытием не являются

## Персонаж по умолчанию

**Белый классический UE4 mannequin:**
- Pawn: `BP_MainCharCover_UE4M`
- Mesh: `SK_MannequinCover`

## Крупный враг-преследователь

На `LevelCover` стоит **`BP_GiantPursuer`**:
- тот же манекен (`SK_MannequinCover`)
- анимация: **`Anim_ThirdPersonWalk`** (руки вниз), play rate **~0.63**
- скорость **161**
- преследует игрока: `AddActorWorldOffset` (sweep) + поворот к цели + `SimpleMoveToActor` по навмешу
- визуальный масштаб mesh **×1.5**
- не атакует

Ассет: `/Game/Voyager/Blueprints/Characters/BP_GiantPursuer`

Звук укрытия отключён (`PlaySound2D` в `BP_ActionCover` / `BP_MainCharCoverParent`).

Высота преследователя: mesh scale **×1.5**, смещение mesh по Z как у героя (`-84.19`), чтобы стопы стояли на крыше. Капсула остаётся размером героя.

## Смена скинов

Отключена (IMC + UI без Change Mesh).

## Камера

Обычный вид близок к Dead Space: камера ближе, обзор уже, персонаж занимает большую часть кадра. Ноги в кадр не попадают.
Во время спринта камера немного опускается и смотрит вверх.

## Укрытие

| Действие | Клавиша |
|---|---|
| Войти / выйти из укрытия | **Space** |
| Прицел | RMB |
| Огонь | LMB |

Прыжок: **Left Ctrl** (не Space).