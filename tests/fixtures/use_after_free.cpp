void clear(ListNode* head) {
    while (head) {
        delete head;
        head = head->next;
    }
}
int countAndClear(ListNode* head) {
    int count = 0;
    for (ListNode* p = head; p; p = p->next) count++;
    clear(head);
    return count;
}
