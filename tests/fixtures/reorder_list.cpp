void reorderList(ListNode* head) {
    ListNode* prev = nullptr;
    ListNode* curr = head;
    while (curr) {
        ListNode* next = curr->next;
        curr->next = prev;
        prev = curr;
        curr = next;
    }
    ListNode dummy;
    ListNode* tail = &dummy;
    ListNode* up = head;
    ListNode* down = prev;
    while (up && down && up != down) {
        tail->next = up;   up = up->next;     tail = tail->next;
        tail->next = down; down = down->next; tail = tail->next;
    }
}
