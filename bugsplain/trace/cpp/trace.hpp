// Records variables and linked-list nodes while the user's code runs.
// Included once, by the generated harness. The format is described in trace/schema.py.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <memory>
#include <new>
#include <set>
#include <string>
#include <type_traits>
#include <vector>

#define BUGSPLAIN_BEGIN {
#define BUGSPLAIN_END }
#define BUGSPLAIN_VAR(name) bugsplain::var(#name, name)
#define BUGSPLAIN_STEP(...) bugsplain::step(__VA_ARGS__)
#define BUGSPLAIN_LOCAL(name) bugsplain::Local bugsplain_local_##name(std::addressof(name), sizeof(name))

namespace bugsplain {

constexpr int MAX_STEPS = 2000;

struct Node {
    const void* address;
    void (*write)(std::string&, const void*);
};

struct State {
    std::map<uintptr_t, size_t> blocks; // memory that is safe to read: live allocations and locals
    std::map<uintptr_t, int> ids;
    std::map<int, Node> nodes;
    int last_id = 0;
    int steps = 0;
    FILE* trace = nullptr;
    std::set<std::string> untraced;
};

// While true, allocations belong to the tracer and are not part of the user's memory.
inline bool busy = false;
struct Busy {
    bool before = busy;
    Busy() { busy = true; }
    ~Busy() { busy = before; }
};

inline State& state() {
    static State* s = [] { Busy b; return new State; }(); // not busy: operator new would call state() again
    return *s;
}

inline void remember(const void* p, size_t size) {
    Busy b;
    state().blocks[reinterpret_cast<uintptr_t>(p)] = size;
}

// Returns the size of the block, or 0 if it wasn't the user's.
inline size_t forget(const void* p) {
    Busy b;
    State& s = state();
    auto block = s.blocks.find(reinterpret_cast<uintptr_t>(p));
    if (block == s.blocks.end()) return 0;
    auto first = s.ids.lower_bound(block->first), last = s.ids.lower_bound(block->first + block->second);
    for (auto it = first; it != last; ++it) s.nodes.erase(it->second);
    s.ids.erase(first, last);
    size_t size = block->second;
    s.blocks.erase(block);
    return size;
}

struct Local {
    const void* p;
    Local(const void* p, size_t size) : p(p) { remember(p, size); }
    ~Local() { forget(p); }
};

template <class T>
bool alive(const T* p) {
    State& s = state();
    auto at = reinterpret_cast<uintptr_t>(p);
    auto block = s.blocks.upper_bound(at);
    if (block == s.blocks.begin() || at % alignof(T)) return false;
    --block;
    size_t offset = at - block->first;
    return offset < block->second && block->second - offset >= sizeof(T);
}

template <class T, class = void>
struct is_node : std::false_type {};
template <class T>
struct is_node<T, std::void_t<decltype(std::declval<T&>().val),
                              std::enable_if_t<std::is_same_v<decltype(std::declval<T&>().next), T*>>>>
    : std::true_type {};

template <class T>
constexpr bool is_plain = std::is_arithmetic_v<T> || std::is_same_v<T, std::string>;

template <class T>
struct is_plain_vector : std::false_type {};
template <class T>
struct is_plain_vector<std::vector<T>> : std::bool_constant<is_plain<T>> {};

template <class T>
constexpr bool is_array = is_plain_vector<T>::value || (std::is_array_v<T> && is_plain<std::remove_extent_t<T>>);

inline void write_text(std::string& out, const std::string& text) {
    out += '"';
    for (unsigned char c : text) {
        char buffer[8];
        if (c == '"' || c == '\\') (out += '\\') += char(c);
        else if (c < 0x20) out.append(buffer, std::snprintf(buffer, sizeof buffer, "\\u%04x", c));
        else out += char(c);
    }
    out += '"';
}

template <class T>
void write_plain(std::string& out, const T& v) {
    if constexpr (std::is_same_v<T, std::string>) write_text(out, v);
    else if constexpr (std::is_same_v<T, bool>) out += v ? "true" : "false";
    else if constexpr (std::is_same_v<T, char>) {
        if (v >= 0x20 && v < 0x7f) write_text(out, std::string(1, v));
        else out += std::to_string(int(v));
    } else if constexpr (std::is_floating_point_v<T>) {
        char buffer[64];
        std::snprintf(buffer, sizeof buffer, std::isfinite(v) ? "%.17g" : "\"%g\"", double(v));
        out += buffer;
    } else out += std::to_string(v);
}

template <class T>
void write_list(std::string& out, const T& values) {
    out += '[';
    bool first = true;
    for (const auto& v : values) {
        if (!first) out += ", ";
        first = false;
        write_plain<std::decay_t<decltype(v)>>(out, v);
    }
    out += ']';
}

template <class T>
void write_node(std::string& out, const void* address);

template <class T>
void write_ref(std::string& out, const T* p) {
    if (!p) out += "null";
    else if (!alive(p)) out += "\"invalid\"";
    else {
        State& s = state();
        int& id = s.ids[reinterpret_cast<uintptr_t>(p)];
        if (!id) {
            id = ++s.last_id;
            s.nodes[id] = {p, write_node<T>};
        }
        out += "\"n" + std::to_string(id) + "\"";
    }
}

template <class T>
void write_node(std::string& out, const void* address) {
    const T* node = static_cast<const T*>(address);
    out += "{\"val\": ";
    write_plain(out, node->val);
    out += ", \"next\": ";
    write_ref<T>(out, node->next);
    out += '}';
}

template <class T>
struct Var {
    const char* name;
    const T& value;
};
template <class T>
Var<T> var(const char* name, const T& value) {
    return {name, value};
}

inline void write_key(std::string& out, const char* name) {
    if (out.back() != '{') out += ", ";
    ((out += '"') += name) += "\": ";
}

// A type that can't be shown gets its own line with the variable's name, once.
template <class T>
void write_var(std::string& out, const Var<T>& v) {
    using P = std::remove_cv_t<std::remove_pointer_t<T>>;
    if constexpr (is_plain<T>) {
        write_key(out, v.name);
        write_plain(out, v.value);
    } else if constexpr (is_node<P>::value) {
        write_key(out, v.name);
        std::string ref;
        if constexpr (std::is_pointer_v<T>) write_ref<P>(ref, v.value);
        else write_ref<P>(ref, std::addressof(v.value));
        out += ref == "null" ? ref : "{\"ref\": " + ref + "}";
    } else if constexpr (!is_array<T>) {
        if (state().untraced.insert(v.name).second)
            std::fprintf(state().trace, "{\"untraced\": \"%s\"}\n", v.name);
    }
}

template <class T>
void write_array(std::string& out, const Var<T>& v) {
    if constexpr (is_array<T>) {
        write_key(out, v.name);
        write_list(out, v.value);
    }
}

template <class... T>
void step(int line, const Var<T>&... vars) {
    State& s = state();
    if (s.steps > MAX_STEPS) return;
    Busy b;
    std::string out;
    if (++s.steps > MAX_STEPS) out = "{\"truncated\": true}\n";
    else {
        out = "{\"step\": " + std::to_string(s.steps) + ", \"line\": " + std::to_string(line) + ", \"vars\": {";
        (write_var(out, vars), ...);
        out += "}, \"heap\": {";
        // Writing a node can discover the next one. It gets a higher id, so this loop reaches it, and a cycle ends it.
        for (auto& [id, node] : s.nodes) {
            write_key(out, ("n" + std::to_string(id)).c_str());
            node.write(out, node.address);
        }
        out += "}, \"arrays\": {";
        (write_array(out, vars), ...);
        out += "}}\n";
    }
    std::fwrite(out.data(), 1, out.size(), s.trace);
    std::fflush(s.trace); // the next line may crash
}

// --- used by the harness to pass arguments and read the result ---

template <class T>
T* make_list(const std::vector<std::decay_t<decltype(std::declval<T&>().val)>>& values) {
    T *head = nullptr, *tail = nullptr;
    for (const auto& v : values) {
        T* node;
        if constexpr (std::is_constructible_v<T, decltype(v)>) node = new T(v);
        else {
            node = new T();
            node->val = v;
        }
        node->next = nullptr;
        (tail ? tail->next : head) = node;
        tail = node;
    }
    return head;
}

template <class T>
void write_result(std::string& out, const T& v) {
    if constexpr (std::is_pointer_v<T>) {
        std::map<const void*, size_t> seen;
        std::string values = "[", end;
        for (auto p = v; p; p = p->next) {
            if (!alive(p)) end = "\"invalid_after\": true";
            else if (seen.count(p)) end = "\"back_to\": " + std::to_string(seen[p]);
            if (!end.empty()) break;
            if (!seen.empty()) values += ", ";
            seen.emplace(p, seen.size());
            write_plain(values, p->val);
        }
        values += ']';
        if (end.empty()) out += values;
        else out += (end[1] == 'b' ? "{\"cycle\": " : "{\"list\": ") + values + ", " + end + "}";
    } else if constexpr (is_plain<T>) write_plain(out, v);
    else if constexpr (is_plain_vector<T>::value) write_list(out, v);
    else {
        out += '[';
        for (const auto& item : v) {
            if (out.back() != '[') out += ", ";
            write_result(out, item);
        }
        out += ']';
    }
}

template <class T>
void save_result(const char* path, const T& v) {
    Busy b;
    std::string out;
    write_result(out, v);
    FILE* f = std::fopen(path, "w");
    std::fwrite(out.data(), 1, out.size(), f);
    std::fclose(f);
}

} // namespace bugsplain

// Every allocation is remembered, so a pointer is followed only when it points at live memory.
// New and freed memory is filled with 0xAA, so that reading it too early or too late goes wrong on every run.
void* operator new(size_t size) {
    void* p = std::malloc(size ? size : 1);
    if (!p) throw std::bad_alloc();
    std::memset(p, 0xAA, size);
    if (!bugsplain::busy) bugsplain::remember(p, size);
    return p;
}
void operator delete(void* p) noexcept {
    if (size_t size = p && !bugsplain::busy ? bugsplain::forget(p) : 0) {
        std::memset(p, 0xAA, size);
        // Not given back until there is a lot of it: the system may wipe or reuse it, and hide a use after free.
        static size_t kept = 0;
        if ((kept += size) < (64 << 20)) return;
    }
    std::free(p);
}
void operator delete(void* p, size_t) noexcept { operator delete(p); }
