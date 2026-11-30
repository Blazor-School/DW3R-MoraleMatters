// The attack wrapper returns before HP changes. Pair its result with the native damage commit.
namespace
{
constexpr size_t QueueSize = 128;
constexpr size_t CacheSize = 2048;
constexpr uint64_t ProjectileFlags = 0x60000000;

struct CacheEntry { void* object; int slot; };

using ApplyHit = void (*)(void*, void**, float*);
using CommitDamage = void (*)(void*, void*);
using GoreHealthFn = float (*)(void*);
GoreHealthFn GoreHealth;
ApplyHit calculate;
CommitDamage commit;

std::atomic<DWORD> captureThread;
GoreImpact pending[CacheSize];
GoreImpact queue[QueueSize];
CacheEntry slots[CacheSize];
GoreStatistics stats;
size_t readCursor, writeCursor;
uint64_t sequence;

template<class T> T field(const void* base, size_t offset)
{
    T value;
    std::memcpy(&value, static_cast<const uint8_t*>(base) + offset, sizeof(value));
    return value;
}

bool liveGoreObject(const void* actor)
{
    return actor && !(field<uint32_t>(actor, 8) & 0x40000000);
}

GorePosition position(const void* actor)
{
    const auto* root = field<void*>(actor, 0x1C0);
    return root ? field<GorePosition>(root, 0x200) : GorePosition{NAN, NAN, NAN};
}

bool onCaptureThread()
{
    const DWORD thread = captureThread.load(std::memory_order_relaxed);
    return thread && thread == GetCurrentThreadId();
}

void ObserveGoreHit(void* attack, void** victimSlot, float* applied)
{
    if (!onCaptureThread() || !attack || !victimSlot || !applied)
    {
        calculate(attack, victimSlot, applied);
        return;
    }

    void* victim = *victimSlot;
    void* attacker = field<void*>(attack, 0x3A0);
    if (!liveGoreObject(victim) || !liveGoreObject(attacker) || attacker == victim)
    {
        calculate(attack, victimSlot, applied);
        return;
    }

    const auto flags = field<uint64_t>(attack, 0x2E0);
    GoreImpact hit{attacker, victim, field<void*>(victim, 0x698), field<int>(attacker, 0xC), field<int>(victim, 0xC),
        flags, GetTickCount64(), 0, GoreHealth(victim), 0, position(attacker), position(victim),
        flags & ProjectileFlags ? position(attack) : GorePosition{NAN, NAN, NAN}};
    calculate(attack, victimSlot, applied);
    ++stats.calls;

    auto& previous = pending[static_cast<unsigned>(hit.victimIndex) % CacheSize];
    if (previous.victim)
    {
        previous = {};
        ++stats.noLoss;
    }
    if (!std::isfinite(*applied) || *applied <= 0 || !hit.attributes || !std::isfinite(hit.before) || hit.before <= 0)
    {
        ++stats.noResult;
        return;
    }
    previous = hit;
}

void ObserveGoreCommit(void* attributes, void* actor)
{
    if (!onCaptureThread() || !attributes || !liveGoreObject(actor))
    {
        commit(attributes, actor);
        return;
    }

    const int index = field<int>(actor, 0xC);
    auto& item = pending[static_cast<unsigned>(index) % CacheSize];
    if (item.victim != actor || item.victimIndex != index || item.attributes != attributes)
    {
        commit(attributes, actor);
        return;
    }

    GoreImpact hit = item;
    item = {};
    const float before = GoreHealth(actor);
    commit(attributes, actor);
    if (GetTickCount64() - hit.timestamp > 45 || !liveGoreObject(actor) || index != field<int>(actor, 0xC))
    {
        ++stats.noLoss;
        return;
    }
    const float after = GoreHealth(actor);
    if (!std::isfinite(before) || !std::isfinite(after) || before <= 0 || !(after < before) || std::abs(before - hit.before) > 0.001f)
    {
        ++stats.noLoss;
        return;
    }

    ++stats.confirmed;
    hit.before = before;
    hit.after = after;
    hit.id = ++sequence;
    if (writeCursor - readCursor == QueueSize)
    {
        ++readCursor;
        ++stats.overflow;
    }
    queue[writeCursor++ % QueueSize] = hit;
}

int slotOf(void* object, int index, void* const* characters, int count)
{
    auto& entry = slots[static_cast<unsigned>(index) % CacheSize];
    if (entry.object == object && entry.slot < count && characters[entry.slot] == object)
        return liveGoreObject(object) && field<int>(object, 0xC) == index ? entry.slot + 1 : 0;
    for (int i = 0; i < count; ++i)
    {
        if (characters[i] == object && liveGoreObject(object) && field<int>(object, 0xC) == index)
        {
            entry = {object, i};
            return i + 1;
        }
    }
    return 0;
}
}

void CaptureGoreImpacts(bool enabled)
{
    readCursor = writeCursor = 0;
    memset(slots, 0, sizeof(slots));
    memset(pending, 0, sizeof(pending));
    captureThread.store(enabled ? GetCurrentThreadId() : 0, std::memory_order_relaxed);
    if (enabled)
        stats = {};
}

GoreStatistics ReadGoreStatistics()
{
    return stats;
}

bool ReadGoreImpact(void* manager, GoreImpact& impact, int& victim, int& attacker)
{
    if (readCursor == writeCursor || !onCaptureThread() || !Readable(manager, 0x60))
        return false;
    const auto* characters = field<void* const*>(manager, 0x50);
    const int count = field<int>(manager, 0x58);
    if (count <= 0 || count > 16384 || !Readable(characters, count * sizeof(void*)))
    {
        readCursor = writeCursor;
        return false;
    }

    const auto now = GetTickCount64();
    while (readCursor < writeCursor)
    {
        const auto& hit = queue[readCursor++ % QueueSize];
        if (now - hit.timestamp > 100)
            continue;
        victim = slotOf(hit.victim, hit.victimIndex, characters, count);
        attacker = slotOf(hit.attacker, hit.attackerIndex, characters, count);
        if (victim && attacker)
        {
            impact = hit;
            return true;
        }
    }
    return false;
}
