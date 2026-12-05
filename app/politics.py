import asyncio
import json

import aiosqlite


_write_lock = asyncio.Lock()


async def _audit(
    connection: aiosqlite.Connection,
    discord_user_id: str,
    citizen_id: int,
    action: str,
    target_type: str,
    target_id: int | str,
    details: dict | None = None,
) -> None:
    await connection.execute(
        """
        INSERT INTO audit_logs (
            actor_citizen_id, actor_discord_user_id, action,
            target_type, target_id, details
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            citizen_id,
            discord_user_id,
            action,
            target_type,
            str(target_id),
            json.dumps(details or {}, ensure_ascii=False),
        ),
    )


async def register_citizen(
    connection: aiosqlite.Connection,
    discord_user_id: str,
    display_name: str,
) -> tuple[bool, int]:
    async with _write_lock:
        await connection.execute("BEGIN IMMEDIATE")
        try:
            async with connection.execute(
                "SELECT id, status FROM citizens WHERE discord_user_id = ?",
                (discord_user_id,),
            ) as cursor:
                citizen = await cursor.fetchone()

            if citizen is not None:
                if citizen["status"] != "active":
                    raise ValueError("このアカウントは登録できない状態です。")
                await connection.execute(
                    "UPDATE citizens SET display_name = ? WHERE id = ?",
                    (display_name, citizen["id"]),
                )
                await connection.commit()
                return False, citizen["id"]

            cursor = await connection.execute(
                """
                INSERT INTO citizens (discord_user_id, display_name)
                VALUES (?, ?)
                """,
                (discord_user_id, display_name),
            )
            citizen_id = cursor.lastrowid
            await _audit(
                connection,
                discord_user_id,
                citizen_id,
                "citizen.register",
                "citizen",
                citizen_id,
            )
            await connection.commit()
            return True, citizen_id
        except Exception:
            await connection.rollback()
            raise


async def get_citizen(
    connection: aiosqlite.Connection,
    discord_user_id: str,
) -> aiosqlite.Row | None:
    async with connection.execute(
        """
        SELECT id, display_name, status, registered_at
        FROM citizens
        WHERE discord_user_id = ?
        """,
        (discord_user_id,),
    ) as cursor:
        return await cursor.fetchone()


async def create_party(
    connection: aiosqlite.Connection,
    discord_user_id: str,
    name: str,
    abbreviation: str,
    description: str,
) -> int:
    name = name.strip()
    abbreviation = abbreviation.strip()
    description = description.strip()

    if not 2 <= len(name) <= 30:
        raise ValueError("政党名は2〜30文字で入力してください。")
    if not 2 <= len(abbreviation) <= 8 or any(c.isspace() for c in abbreviation):
        raise ValueError("略称は空白なしの2〜8文字で入力してください。")
    if len(description) > 300:
        raise ValueError("説明は300文字以内で入力してください。")

    async with _write_lock:
        await connection.execute("BEGIN IMMEDIATE")
        try:
            async with connection.execute(
                """
                SELECT id, status FROM citizens
                WHERE discord_user_id = ?
                """,
                (discord_user_id,),
            ) as cursor:
                citizen = await cursor.fetchone()

            if citizen is None or citizen["status"] != "active":
                raise ValueError("先に /register で国民登録してください。")

            async with connection.execute(
                """
                SELECT 1 FROM party_memberships
                WHERE citizen_id = ? AND left_at IS NULL
                """,
                (citizen["id"],),
            ) as cursor:
                membership = await cursor.fetchone()

            if membership is not None:
                raise ValueError("すでに政党に所属しています。設立するには先に脱退してください。")

            cursor = await connection.execute(
                """
                INSERT INTO parties (name, abbreviation, description)
                VALUES (?, ?, ?)
                """,
                (name, abbreviation, description),
            )
            party_id = cursor.lastrowid
            await connection.execute(
                """
                INSERT INTO party_memberships (party_id, citizen_id, role)
                VALUES (?, ?, 'leader')
                """,
                (party_id, citizen["id"]),
            )
            await _audit(
                connection,
                discord_user_id,
                citizen["id"],
                "party.create",
                "party",
                party_id,
                {"name": name, "abbreviation": abbreviation},
            )
            await connection.commit()
            return party_id
        except aiosqlite.IntegrityError as exc:
            await connection.rollback()
            raise ValueError("同じ政党名または略称がすでに使用されています。") from exc
        except Exception:
            await connection.rollback()
            raise


async def list_parties(
    connection: aiosqlite.Connection,
) -> list[aiosqlite.Row]:
    async with connection.execute(
        """
        SELECT p.id, p.name, p.abbreviation, p.description,
               COUNT(pm.id) AS member_count
        FROM parties AS p
        LEFT JOIN party_memberships AS pm
            ON pm.party_id = p.id AND pm.left_at IS NULL
        WHERE p.status = 'active'
        GROUP BY p.id
        ORDER BY member_count DESC, p.name COLLATE NOCASE
        """
    ) as cursor:
        return await cursor.fetchall()


async def get_party(
    connection: aiosqlite.Connection,
    name: str,
) -> aiosqlite.Row | None:
    async with connection.execute(
        """
        SELECT p.id, p.name, p.abbreviation, p.description,
               COUNT(pm.id) AS member_count,
               MAX(CASE WHEN pm.role = 'leader' THEN c.display_name END) AS leader_name
        FROM parties AS p
        LEFT JOIN party_memberships AS pm
            ON pm.party_id = p.id AND pm.left_at IS NULL
        LEFT JOIN citizens AS c ON c.id = pm.citizen_id
        WHERE p.status = 'active' AND p.name = ?
        GROUP BY p.id
        """,
        (name.strip(),),
    ) as cursor:
        return await cursor.fetchone()


async def join_party(
    connection: aiosqlite.Connection,
    discord_user_id: str,
    party_name: str,
) -> None:
    async with _write_lock:
        await connection.execute("BEGIN IMMEDIATE")
        try:
            async with connection.execute(
                """
                SELECT id FROM citizens
                WHERE discord_user_id = ? AND status = 'active'
                """,
                (discord_user_id,),
            ) as cursor:
                citizen = await cursor.fetchone()

            if citizen is None:
                raise ValueError("先に /register で国民登録してください。")

            async with connection.execute(
                """
                SELECT id, name FROM parties
                WHERE name = ? AND status = 'active'
                """,
                (party_name.strip(),),
            ) as cursor:
                party = await cursor.fetchone()

            if party is None:
                raise ValueError("指定された政党が見つかりません。")

            async with connection.execute(
                """
                SELECT 1 FROM party_memberships
                WHERE citizen_id = ? AND left_at IS NULL
                """,
                (citizen["id"],),
            ) as cursor:
                membership = await cursor.fetchone()

            if membership is not None:
                raise ValueError("すでに政党に所属しています。")

            cursor = await connection.execute(
                """
                INSERT INTO party_memberships (party_id, citizen_id, role)
                VALUES (?, ?, 'member')
                """,
                (party["id"], citizen["id"]),
            )
            await _audit(
                connection,
                discord_user_id,
                citizen["id"],
                "party.join",
                "party_membership",
                cursor.lastrowid,
                {"party_id": party["id"]},
            )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise


async def leave_party(
    connection: aiosqlite.Connection,
    discord_user_id: str,
) -> None:
    async with _write_lock:
        await connection.execute("BEGIN IMMEDIATE")
        try:
            async with connection.execute(
                """
                SELECT c.id AS citizen_id, pm.id AS membership_id,
                       pm.role, pm.party_id
                FROM citizens AS c
                JOIN party_memberships AS pm ON pm.citizen_id = c.id
                WHERE c.discord_user_id = ?
                  AND c.status = 'active'
                  AND pm.left_at IS NULL
                """,
                (discord_user_id,),
            ) as cursor:
                membership = await cursor.fetchone()

            if membership is None:
                raise ValueError("所属している政党がありません。")
            if membership["role"] == "leader":
                raise ValueError("代表者は先に /party-transfer で代表者を引き継いでください。")

            await connection.execute(
                """
                UPDATE party_memberships
                SET left_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (membership["membership_id"],),
            )
            await _audit(
                connection,
                discord_user_id,
                membership["citizen_id"],
                "party.leave",
                "party",
                membership["party_id"],
            )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise


async def transfer_party_leadership(
    connection: aiosqlite.Connection,
    discord_user_id: str,
    target_discord_user_id: str,
) -> None:
    if discord_user_id == target_discord_user_id:
        raise ValueError("自分自身には引き継げません。")

    async with _write_lock:
        await connection.execute("BEGIN IMMEDIATE")
        try:
            async with connection.execute(
                """
                SELECT c.id AS citizen_id, pm.party_id, pm.id AS membership_id
                FROM citizens AS c
                JOIN party_memberships AS pm ON pm.citizen_id = c.id
                WHERE c.discord_user_id = ?
                  AND c.status = 'active'
                  AND pm.left_at IS NULL
                  AND pm.role = 'leader'
                """,
                (discord_user_id,),
            ) as cursor:
                leader = await cursor.fetchone()

            if leader is None:
                raise ValueError("あなたは政党の代表者ではありません。")

            async with connection.execute(
                """
                SELECT c.id AS citizen_id, pm.id AS membership_id
                FROM citizens AS c
                JOIN party_memberships AS pm ON pm.citizen_id = c.id
                WHERE c.discord_user_id = ?
                  AND c.status = 'active'
                  AND pm.party_id = ?
                  AND pm.left_at IS NULL
                  AND pm.role = 'member'
                """,
                (target_discord_user_id, leader["party_id"]),
            ) as cursor:
                target = await cursor.fetchone()

            if target is None:
                raise ValueError("引き継ぎ先は同じ政党に所属する党員である必要があります。")

            await connection.execute(
                "UPDATE party_memberships SET role = 'member' WHERE id = ?",
                (leader["membership_id"],),
            )
            await connection.execute(
                "UPDATE party_memberships SET role = 'leader' WHERE id = ?",
                (target["membership_id"],),
            )
            await _audit(
                connection,
                discord_user_id,
                leader["citizen_id"],
                "party.transfer_leadership",
                "party",
                leader["party_id"],
                {"new_leader_citizen_id": target["citizen_id"]},
            )
            await connection.commit()
        except Exception:
            await connection.rollback()
            raise
