            std::vector<std::uint64_t> work(2*n);
            q.resize(n+1);
            r.resize(n);
            if (!divrem_into({a.words_.data(),a.words_.size()}, {b.words_.data(),n},
                             {q.data(),q.size()}, {r.data(),n}, {work.data(),work.size()}))
                throw std::logic_error("invalid internal division buffers");
            return {from_words(std::move(q)),from_words(std::move(r))};
        }
