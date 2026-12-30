struct Edit {
    string val;
    Edit* next;
};

// Puts a new edit on top and keeps only the newest `limit` edits.
Edit* record(Edit* history, string text, int limit) {
    Edit* added = new Edit{text, nullptr};
    if (history) added->next = history->next;
    Edit* last = added;
    int kept = 1;
    while (last->next && kept < limit) {
        last = last->next;
        kept++;
    }
    last->next = nullptr;
    return added;
}
